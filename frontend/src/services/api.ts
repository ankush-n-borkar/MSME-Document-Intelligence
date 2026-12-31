import {
  AuthTokenResponse,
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
  SetupStatusResponse,
  Supplier,
  UserCreatePayload,
  UserUpdatePayload,
} from '@/types';

const API_BASE = '/api/v1';
const TOKEN_KEY = 'documind_auth_token';
export const AUTH_EXPIRED_EVENT = 'documind:auth-expired';

export function getStoredToken(): string | null {
  return window.localStorage.getItem(TOKEN_KEY) || window.sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null, rememberMe = true): void {
  window.localStorage.removeItem(TOKEN_KEY);
  window.sessionStorage.removeItem(TOKEN_KEY);
  if (token) {
    if (rememberMe) {
      window.localStorage.setItem(TOKEN_KEY, token);
    } else {
      window.sessionStorage.setItem(TOKEN_KEY, token);
    }
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init?.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers });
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
    if (response.status === 401 && !path.startsWith('/auth/login') && !path.startsWith('/auth/setup')) {
      setStoredToken(null);
      window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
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

  createUser: (payload: UserCreatePayload) =>
    request<AppUser>('/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  updateUser: (userId: number, payload: UserUpdatePayload) =>
    request<AppUser>(`/users/${userId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getSetupStatus: () =>
    request<SetupStatusResponse>('/auth/setup-status'),

  setupInitialAdmin: (payload: {
    name: string;
    email: string;
    password: string;
    business_id?: number;
    phone?: string;
  }) =>
    request<AuthTokenResponse>('/auth/setup-admin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string; remember_me?: boolean }) =>
    request<AuthTokenResponse>('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  logout: () =>
    request<{ success: boolean; message: string }>('/auth/logout', { method: 'POST' }),

  getMe: () =>
    request<AppUser>('/auth/me'),

  updateProfile: (payload: { name: string; phone?: string }) =>
    request<AppUser>('/auth/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  changePassword: (payload: { current_password: string; new_password: string }) =>
    request<{ success: boolean; message: string }>('/auth/change-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getSuppliers: (businessId?: number) =>
    request<Supplier[]>(`/suppliers${queryString({ business_id: businessId })}`),

  getProducts: (supplierId?: number, category?: string) =>
    request<Product[]>(`/products${queryString({ supplier_id: supplierId, category })}`),
};
