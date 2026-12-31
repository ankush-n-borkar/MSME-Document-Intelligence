export type DocumentStatus = 'pending' | 'processing' | 'completed' | 'failed' | 'rejected';

export type DocumentTypeName = 'invoice' | 'purchase_order' | 'delivery_challan' | 'quotation' | 'receipt';

export interface DocumentItem {
  document_id: number;
  user_id: number;
  type_id: number | null;
  type_name?: string | null;
  file_name: string;
  file_type: string;
  upload_date: string;
  status: DocumentStatus;
  confidence_score: number | null;
  file_path?: string | null;
  uploaded_by?: string | null;
  business_id?: number | null;
  business_name?: string | null;
  total_amount?: number | null;
  is_archived?: boolean;
  archived_at?: string | null;
}

export interface ExtractedFieldItem {
  field_id?: number;
  field_name: string;
  field_value: string | null;
  confidence_score: number | null;
}

export interface ValidationWarning {
  code: string;
  severity: 'error' | 'warning' | 'info';
  field_name?: string | null;
  message: string;
}

export interface ExtractedLineItem {
  document_item_id?: number;
  product_id?: number | null;
  product_name?: string | null;
  description: string;
  quantity: number | null;
  unit_price: number | null;
  tax_amount?: number;
  discount?: number;
  line_total?: number | null;
}

export interface ExtractionListResponse {
  document_id: number;
  fields: ExtractedFieldItem[];
  raw_ocr_text?: string | null;
  structured_json?: Record<string, any> | null;
  validation_warnings?: ValidationWarning[];
  line_items?: ExtractedLineItem[];
}

export interface DocumentUploadResult {
  document_id: number;
  file_name: string;
  file_type?: string;
  status?: DocumentStatus;
  message: string;
  type_id?: number | null;
  type_name?: string | null;
  confidence_score?: number | null;
  requires_human_review?: boolean;
  ocr_word_count?: number;
  validation_warnings?: ValidationWarning[];
  partial_failure_warning?: string | null;
  stage_timings?: Record<string, unknown> | null;
}

export interface DocumentProcessingStatus {
  document_id: number;
  status: string;
  stage: string;
  progress: number;
  message: string;
  error?: string | null;
  stage_timings?: Record<string, unknown>;
  result?: DocumentUploadResult | null;
}

export interface DocumentVersion {
  version_id: number;
  document_id: number;
  version_no: number;
  file_path: string;
  ocr_text: string;
  extracted_json: Record<string, any>;
  created_at: string;
}

export interface ProcessingLog {
  log_id: number;
  document_id: number;
  model_id: number;
  status: 'started' | 'completed' | 'failed' | 'partial';
  processing_time: number;
  error_message?: string | null;
  created_at: string;
  metadata?: Record<string, any> | null;
}

export interface Business {
  business_id: number;
  business_name: string;
  gstin?: string | null;
  industry_type?: string | null;
  phone?: string | null;
  address?: string | null;
  created_at?: string | null;
}

export interface BusinessCreatePayload {
  business_name: string;
  industry_type: string;
  gstin?: string;
  address?: string;
  city: string;
  state: string;
  pin_code: string;
  phone?: string;
  email?: string;
}

export type UserRole = 'admin' | 'manager' | 'reviewer' | 'staff';

export interface AppUser {
  user_id: number;
  business_id: number;
  name: string;
  email: string;
  role: UserRole;
  business_name?: string;
  phone?: string | null;
  is_active?: boolean;
  last_login_at?: string | null;
  created_at?: string | null;
  permissions?: string[];
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: AppUser;
}

export interface SetupStatusResponse {
  needs_setup: boolean;
  message: string;
}

export interface UserCreatePayload {
  business_id: number;
  name: string;
  email: string;
  password: string;
  role: UserRole;
  phone?: string;
}

export interface UserUpdatePayload {
  business_id?: number;
  name?: string;
  email?: string;
  role?: UserRole;
  phone?: string;
  is_active?: boolean;
}

export interface Supplier {
  supplier_id: number;
  business_id: number;
  supplier_name: string;
  gstin?: string | null;
  contact_person?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  created_at?: string | null;
}

export interface Product {
  product_id: number;
  supplier_id?: number | null;
  supplier_name?: string | null;
  product_name: string;
  hsn_code?: string | null;
  unit?: string | null;
  category?: string | null;
  created_at?: string | null;
}

export interface DashboardStatistics {
  total_documents: number;
  total_invoices: number;
  total_purchase_orders: number;
  total_delivery_challans: number;
  total_suppliers: number;
  total_products: number;
  avg_confidence_score: number;
  total_invoice_spend: number;
  documents_by_status: { status: string; count: number }[];
  documents_by_type: { type_name: string; count: number }[];
  documents_by_review_status: { status: string; count: number }[];
}

export interface DashboardAnalytics {
  success_rate: number;
  completed_documents: number;
  total_documents: number;
  total_invoice_spend: number;
  invoice_count: number;
  average_confidence_score: number;
  supplier_count: number;
  business_count: number;
  monthly_activity: { month: string; total_documents: number; invoices: number; purchase_orders: number }[];
  supplier_spend: { supplier_name: string; spend: number; invoice_count: number }[];
  business_summary: { business_id: number; business_name: string; document_count: number; invoice_spend: number }[];
  confidence_distribution: { range: string; count: number }[];
}

export interface RecentDocument {
  document_id: number;
  file_name: string;
  file_type: string;
  type_name?: string | null;
  status: DocumentStatus;
  confidence_score?: number | null;
  upload_date: string;
  uploaded_by?: string | null;
  business_name?: string | null;
  total_amount?: number | null;
}

export interface MonthlyCount {
  month: string;
  count: number;
  invoices: number;
  purchase_orders: number;
}
