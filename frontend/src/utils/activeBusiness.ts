export const ACTIVE_BUSINESS_KEY = 'documind.active_business_id';
export const ACTIVE_BUSINESS_EVENT = 'documind:active-business-changed';

export function getActiveBusinessId(): number | undefined {
  const raw = window.localStorage.getItem(ACTIVE_BUSINESS_KEY);
  const id = raw ? Number(raw) : NaN;
  return Number.isInteger(id) && id > 0 ? id : undefined;
}

export function setActiveBusinessId(id: number): void {
  window.localStorage.setItem(ACTIVE_BUSINESS_KEY, String(id));
  window.dispatchEvent(new CustomEvent(ACTIVE_BUSINESS_EVENT, { detail: id }));
}
