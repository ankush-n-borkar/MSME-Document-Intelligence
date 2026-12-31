import {
  Business,
  BusinessCreatePayload,
  AppUser,
  DashboardAnalytics,
  DashboardStatistics,
  DocumentItem,
  DocumentProcessingStatus,
  DocumentUploadResult,
  DocumentVersion,
  ExtractionListResponse,
  ProcessingLog,
  Product,
  RecentDocument,
  Supplier,
} from '@/types';

const API_BASE = '/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new Error('The API is unavailable. Check that the backend is running.');
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (Array.isArray(body.detail)) {
        message = body.detail.map((item: any) => item?.msg || JSON.stringify(item)).join('; ');
      } else {
        message = body.detail || message;
      }
    } catch {
      // Keep the HTTP status message when the server did not return JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

function queryString(values: Record<string, string | number | boolean | undefined>): string {
  const query = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== '') query.set(key, String(value));
  });
  const encoded = query.toString();
  return encoded ? `?${encoded}` : '';
}

export const api = {
  getDashboardStatistics: (businessId?: number) =>
    request<DashboardStatistics>(`/dashboard/statistics${queryString({ business_id: businessId })}`),

  getRecentDocuments: (limit = 10, businessId?: number) =>
    request<RecentDocument[]>(`/dashboard/recent-documents${queryString({ limit, business_id: businessId })}`),

  getDashboardAnalytics: (businessId?: number) =>
    request<DashboardAnalytics>(`/dashboard/analytics${queryString({ business_id: businessId })}`),

  getDocuments: (params?: {
    status?: string; type_id?: number; type_name?: string; business_id?: number; search?: string;
    archived?: boolean; sort_by?: string; sort_order?: string; limit?: number; offset?: number;
  }) =>
    request<DocumentItem[]>(`/documents${queryString(params || {})}`),

  getDocumentCount: (params?: {
    status?: string; type_id?: number; type_name?: string; business_id?: number; search?: string; archived?: boolean;
  }) =>
    request<{ total: number }>(`/documents/count${queryString(params || {})}`),

  getDocument: (id: number) =>
    request<DocumentItem>(`/documents/${id}`),

  uploadDocument: (formData: FormData) =>
    request<DocumentUploadResult>('/documents/upload', { method: 'POST', body: formData }),

  reprocessDocument: (id: number, asyncProcessing = true) =>
    request<DocumentUploadResult>(`/documents/${id}/process${queryString({ async_processing: asyncProcessing })}`, {
      method: 'POST',
    }),

  archiveDocument: (id: number) =>
    request<DocumentItem>(`/documents/${id}/archive`, { method: 'POST' }),

  restoreDocument: (id: number) =>
    request<DocumentItem>(`/documents/${id}/restore`, { method: 'POST' }),

  getDocumentProcessingStatus: (id: number) =>
    request<DocumentProcessingStatus>(`/documents/${id}/status`),

  updateDocument: (id: number, data: { status?: string; type_id?: number; confidence_score?: number }) =>
    request<DocumentItem>(`/documents/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteDocument: (id: number) =>
    request<{ success: boolean; message: string }>(`/documents/${id}`, { method: 'DELETE' }),

  getDocumentExtractions: (id: number) =>
    request<ExtractionListResponse>(`/documents/${id}/extractions`),

  updateDocumentExtractions: (
    id: number,
    fields: { field_name: string; field_value: string; confidence_score?: number }[],
    createNewVersion = true,
    comment?: string,
  ) =>
    request<ExtractionListResponse>(`/documents/${id}/extractions`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fields, create_new_version: createNewVersion, comment }),
    }),

  approveDocument: (id: number, comment?: string) =>
    request<{ success: boolean; status: string; message: string }>(`/documents/${id}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ comment }),
    }),

  rejectDocument: (id: number, reason?: string) =>
    request<{ success: boolean; status: string; message: string }>(`/documents/${id}/reject`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    }),

  getDocumentVersions: (id: number) =>
    request<DocumentVersion[]>(`/documents/${id}/versions`),

  getDocumentProcessingLogs: (id: number) =>
    request<ProcessingLog[]>(`/documents/${id}/processing-logs`),

  getBusinesses: () =>
    request<Business[]>('/businesses'),

  createBusiness: (payload: BusinessCreatePayload) =>
    request<Business>('/businesses', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getUsers: (businessId?: number) =>
    request<AppUser[]>(`/users${queryString({ business_id: businessId })}`),

  getSuppliers: (businessId?: number) =>
    request<Supplier[]>(`/suppliers${queryString({ business_id: businessId })}`),

  getProducts: (supplierId?: number, category?: string) =>
    request<Product[]>(`/products${queryString({ supplier_id: supplierId, category })}`),
};
