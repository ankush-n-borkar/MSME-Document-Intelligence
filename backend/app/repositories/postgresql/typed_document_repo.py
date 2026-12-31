from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class TypedDocumentRepository:
    """Handles duplicate checks and confirmed record creation for invoice, purchase_order, and delivery_challan."""

    @staticmethod
    def find_duplicate_number(
        doc_type: str,
        business_id: int,
        doc_number: str,
        exclude_document_id: int | None = None,
    ) -> int | None:
        if not doc_number or not doc_number.strip():
            return None

        table_col_map = {
            "invoice": ("invoice", "invoice_number", "invoice_id"),
            "purchase_order": ("purchase_order", "po_number", "po_id"),
            "delivery_challan": ("delivery_challan", "dc_number", "dc_id"),
        }
        if doc_type not in table_col_map:
            return None

        table, col, pk_col = table_col_map[doc_type]
        params: list[Any] = [business_id, doc_number.strip()]
        exclude_clause = ""
        if exclude_document_id is not None:
            exclude_clause = "AND (document_id IS NULL OR document_id <> %s)"
            params.append(exclude_document_id)

        query = f"""
            SELECT {pk_col} AS record_id
            FROM {table}
            WHERE business_id = %s
              AND LOWER({col}) = LOWER(%s)
              {exclude_clause}
            LIMIT 1;
        """
        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            row = cur.fetchone()
            return int(row["record_id"]) if row else None

    @staticmethod
    def _normalize_supplier_name(name: str) -> str:
        import re
        cleaned = re.sub(r"[^\w\s]", " ", name.lower())
        return re.sub(r"\s+", " ", cleaned).strip()

    @staticmethod
    def _resolve_supplier_id(
        cur: Any,
        business_id: int,
        gstin: str | None,
        supplier_name: str | None,
    ) -> int | None:
        if gstin:
            cur.execute(
                "SELECT supplier_id FROM supplier WHERE business_id = %s AND UPPER(gstin) = UPPER(%s) LIMIT 1;",
                (business_id, gstin.strip()),
            )
            row = cur.fetchone()
            if row:
                return int(row["supplier_id"])

        if supplier_name:
            norm_target = TypedDocumentRepository._normalize_supplier_name(supplier_name)
            if len(norm_target) < 4:
                return None

            cur.execute(
                "SELECT supplier_id, supplier_name FROM supplier WHERE business_id = %s ORDER BY supplier_id;",
                (business_id,),
            )
            candidates = cur.fetchall()
            # 1. Exact normalized match
            for row in candidates:
                if TypedDocumentRepository._normalize_supplier_name(row["supplier_name"]) == norm_target:
                    return int(row["supplier_id"])
            # 2. Unique safe containment match (at least 6 chars so generic words cannot false-match)
            if len(norm_target) >= 6:
                partial_matches = [
                    int(row["supplier_id"])
                    for row in candidates
                    if norm_target in TypedDocumentRepository._normalize_supplier_name(row["supplier_name"])
                    or TypedDocumentRepository._normalize_supplier_name(row["supplier_name"]) in norm_target
                ]
                if len(partial_matches) == 1:
                    return partial_matches[0]
        return None

    @staticmethod
    def promote_approved_document(
        document_id: int,
        business_id: int,
        doc_type: str,
        fields_map: dict[str, str],
        items: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """
        Persist confirmed Invoice / PurchaseOrder / DeliveryChallan and its line items
        into PostgreSQL upon human approval. Quotations and Receipts stay in document + document_item
        per approved SCHEMA_MAPPING.md §4.4.
        """
        if doc_type not in {"invoice", "purchase_order", "delivery_challan"}:
            return None

        with get_db_cursor() as cur:
            supplier_id = TypedDocumentRepository._resolve_supplier_id(
                cur,
                business_id=business_id,
                gstin=fields_map.get("gstin_supplier"),
                supplier_name=fields_map.get("supplier_name"),
            )

            if doc_type == "invoice":
                inv_num = fields_map.get("invoice_number") or f"INV-DOC-{document_id}"
                cur.execute("SELECT invoice_id FROM invoice WHERE document_id = %s;", (document_id,))
                existing = cur.fetchone()
                total_amt = _safe_float(fields_map.get("total_amount"))
                inv_date = _safe_date(fields_map.get("invoice_date"))
                due_date = _safe_date(fields_map.get("due_date"))

                if existing:
                    invoice_id = int(existing["invoice_id"])
                    cur.execute(
                        """
                        UPDATE invoice
                        SET supplier_id = COALESCE(%s, supplier_id),
                            invoice_number = %s,
                            invoice_date = %s,
                            due_date = %s,
                            total_amount = %s,
                            status = 'confirmed'
                        WHERE invoice_id = %s;
                        """,
                        (supplier_id, inv_num, inv_date, due_date, total_amt, invoice_id),
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO invoice (
                            document_id, business_id, supplier_id,
                            invoice_number, invoice_date, due_date, total_amount, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'confirmed')
                        ON CONFLICT (invoice_number, business_id) DO UPDATE
                        SET document_id = EXCLUDED.document_id,
                            supplier_id = COALESCE(EXCLUDED.supplier_id, invoice.supplier_id),
                            invoice_date = COALESCE(EXCLUDED.invoice_date, invoice.invoice_date),
                            due_date = COALESCE(EXCLUDED.due_date, invoice.due_date),
                            total_amount = COALESCE(EXCLUDED.total_amount, invoice.total_amount),
                            status = 'confirmed'
                        RETURNING invoice_id;
                        """,
                        (document_id, business_id, supplier_id, inv_num, inv_date, due_date, total_amt),
                    )
                    invoice_id = int(cur.fetchone()["invoice_id"])

                if items:
                    cur.execute("DELETE FROM invoice_item WHERE invoice_id = %s;", (invoice_id,))
                    doc_tax = max(0.0, _safe_float(fields_map.get("tax_amount")) or 0.0)
                    for idx, it in enumerate(items):
                        qty = _safe_float(it.get("quantity")) or 1.0
                        if qty <= 0:
                            continue
                        unit_price = max(0.0, _safe_float(it.get("unit_price")) or 0.0)
                        item_tax = max(0.0, _safe_float(it.get("tax_amount")) or 0.0)
                        discount = max(0.0, _safe_float(it.get("discount")) or 0.0)
                        if (
                            len(items) == 1
                            and idx == 0
                            and item_tax == 0.0
                            and doc_tax > 0.0
                            and total_amt is not None
                            and abs((qty * unit_price - discount + doc_tax) - total_amt) <= 0.05
                        ):
                            item_tax = doc_tax
                        cur.execute(
                            """
                            INSERT INTO invoice_item (invoice_id, product_id, quantity, unit_price, tax_amount, discount)
                            VALUES (%s, %s, %s, %s, %s, %s);
                            """,
                            (
                                invoice_id,
                                it.get("product_id"),
                                qty,
                                unit_price,
                                item_tax,
                                discount,
                            ),
                        )
                return {"table": "invoice", "record_id": invoice_id}

            if doc_type == "purchase_order":
                po_num = fields_map.get("po_number") or f"PO-DOC-{document_id}"
                cur.execute("SELECT po_id FROM purchase_order WHERE document_id = %s;", (document_id,))
                existing = cur.fetchone()
                total_amt = _safe_float(fields_map.get("total_amount"))
                po_date = _safe_date(fields_map.get("po_date"))
                exp_date = _safe_date(fields_map.get("expected_delivery_date"))

                if existing:
                    po_id = int(existing["po_id"])
                    cur.execute(
                        """
                        UPDATE purchase_order
                        SET supplier_id = COALESCE(%s, supplier_id),
                            po_number = %s,
                            po_date = %s,
                            expected_date = %s,
                            total_amount = %s,
                            status = 'sent'
                        WHERE po_id = %s;
                        """,
                        (supplier_id, po_num, po_date, exp_date, total_amt, po_id),
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO purchase_order (
                            document_id, business_id, supplier_id,
                            po_number, po_date, expected_date, status, total_amount
                        ) VALUES (%s, %s, %s, %s, %s, %s, 'sent', %s)
                        ON CONFLICT (po_number, business_id) DO UPDATE
                        SET document_id = EXCLUDED.document_id,
                            supplier_id = COALESCE(EXCLUDED.supplier_id, purchase_order.supplier_id),
                            po_date = COALESCE(EXCLUDED.po_date, purchase_order.po_date),
                            expected_date = COALESCE(EXCLUDED.expected_date, purchase_order.expected_date),
                            total_amount = COALESCE(EXCLUDED.total_amount, purchase_order.total_amount),
                            status = 'sent'
                        RETURNING po_id;
                        """,
                        (document_id, business_id, supplier_id, po_num, po_date, exp_date, total_amt),
                    )
                    po_id = int(cur.fetchone()["po_id"])

                if items:
                    cur.execute("DELETE FROM purchase_order_item WHERE po_id = %s;", (po_id,))
                    for it in items:
                        qty = _safe_float(it.get("quantity")) or 1.0
                        if qty <= 0:
                            continue
                        cur.execute(
                            """
                            INSERT INTO purchase_order_item (po_id, product_id, quantity, unit_price)
                            VALUES (%s, %s, %s, %s);
                            """,
                            (po_id, it.get("product_id"), qty, max(0.0, _safe_float(it.get("unit_price")) or 0.0)),
                        )
                return {"table": "purchase_order", "record_id": po_id}

            # delivery_challan
            dc_num = fields_map.get("challan_number") or f"DC-DOC-{document_id}"
            cur.execute("SELECT dc_id FROM delivery_challan WHERE document_id = %s;", (document_id,))
            existing = cur.fetchone()
            dc_date = _safe_date(fields_map.get("challan_date"))
            vehicle_no = fields_map.get("vehicle_number")

            if existing:
                dc_id = int(existing["dc_id"])
                cur.execute(
                    """
                    UPDATE delivery_challan
                    SET supplier_id = COALESCE(%s, supplier_id),
                        dc_number = %s,
                        dc_date = %s,
                        vehicle_number = %s,
                        status = 'dispatched'
                    WHERE dc_id = %s;
                    """,
                    (supplier_id, dc_num, dc_date, vehicle_no, dc_id),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO delivery_challan (
                        document_id, business_id, supplier_id,
                        dc_number, dc_date, vehicle_number, status
                    ) VALUES (%s, %s, %s, %s, %s, %s, 'dispatched')
                    ON CONFLICT (dc_number, business_id) DO UPDATE
                    SET document_id = EXCLUDED.document_id,
                        supplier_id = COALESCE(EXCLUDED.supplier_id, delivery_challan.supplier_id),
                        dc_date = COALESCE(EXCLUDED.dc_date, delivery_challan.dc_date),
                        vehicle_number = COALESCE(EXCLUDED.vehicle_number, delivery_challan.vehicle_number),
                        status = 'dispatched'
                    RETURNING dc_id;
                    """,
                    (document_id, business_id, supplier_id, dc_num, dc_date, vehicle_no),
                )
                dc_id = int(cur.fetchone()["dc_id"])

            if items:
                cur.execute("DELETE FROM delivery_challan_item WHERE dc_id = %s;", (dc_id,))
                for it in items:
                    qty = _safe_float(it.get("quantity")) or 1.0
                    if qty <= 0:
                        continue
                    cur.execute(
                        """
                        INSERT INTO delivery_challan_item (dc_id, product_id, quantity)
                        VALUES (%s, %s, %s);
                        """,
                        (dc_id, it.get("product_id"), qty),
                    )
            return {"table": "delivery_challan", "record_id": dc_id}


def _safe_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(str(val).replace(",", "").strip())
    except ValueError:
        return None


def _safe_date(val: str | None) -> str | None:
    if not val:
        return None
    import re
    if re.match(r"^\d{4}-\d{2}-\d{2}$", val.strip()):
        return val.strip()
    return None
