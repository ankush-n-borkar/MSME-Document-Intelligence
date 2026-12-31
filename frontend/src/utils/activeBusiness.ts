export const ACTIVE_BUSINESS_KEY = 'documind.active_business_id';
export const ACTIVE_BUSINESS_EVENT = 'documind:active-business-changed';
export const BUSINESSES_UPDATED_EVENT = 'documind:businesses-updated';

export function getActiveBusinessId(): number | undefined {
  const raw = window.localStorage.getItem(ACTIVE_BUSINESS_KEY);
  const id = raw ? Number(raw) : NaN;
  return Number.isInteger(id) && id > 0 ? id : undefined;
}

export function setActiveBusinessId(id: number): void {
  window.localStorage.setItem(ACTIVE_BUSINESS_KEY, String(id));
  window.dispatchEvent(new CustomEvent(ACTIVE_BUSINESS_EVENT, { detail: id }));
}

export function notifyBusinessesUpdated(newBusinessId?: number): void {
  window.dispatchEvent(new CustomEvent(BUSINESSES_UPDATED_EVENT, { detail: newBusinessId }));
}
