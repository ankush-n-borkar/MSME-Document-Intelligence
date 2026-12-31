from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class ExtractionRepository:
    @staticmethod
    def get_fields_by_document(document_id: int) -> list[dict[str, Any]]:
        query = """
            SELECT field_id, document_id, field_name, field_value, confidence_score
            FROM extracted_data
            WHERE document_id = %s
            ORDER BY field_id;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (document_id,))
            return cur.fetchall()

    @staticmethod
    def replace_extracted_fields(
        document_id: int,
        fields_list: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Atomically replaces extracted fields for a given document."""
        delete_query = "DELETE FROM extracted_data WHERE document_id = %s;"
        insert_query = """
            INSERT INTO extracted_data (document_id, field_name, field_value, confidence_score)
            VALUES (%s, %s, %s, %s)
            RETURNING field_id, document_id, field_name, field_value, confidence_score;
        """
        inserted_rows = []
        with get_db_cursor() as cur:
            cur.execute(delete_query, (document_id,))
            for item in fields_list:
                cur.execute(
                    insert_query,
                    (
                        document_id,
                        item["field_name"],
                        item["field_value"],
                        item.get("confidence_score", 1.0)
                    )
                )
                row = cur.fetchone()
                if row:
                    inserted_rows.append(row)
        return inserted_rows
