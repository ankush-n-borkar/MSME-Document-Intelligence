import { DocumentStatus } from '@/types';

export function formatCurrency(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || isNaN(amount)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '—';
  try {
    const d = new Date(dateStr);
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    }).format(d);
  } catch {
    return dateStr;
  }
}

export function formatDateTime(dateStr: string | null | undefined): string {
  if (!dateStr) return '—';
  try {
    const d = new Date(dateStr);
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(d);
  } catch {
    return dateStr;
  }
}

export function formatConfidence(score: number | null | undefined): string {
  if (score === null || score === undefined || isNaN(score)) return '—';
  const pct = Math.round(score * 100);
  return `${pct}%`;
}

export function getConfidenceBadgeClass(score: number | null | undefined): string {
  if (score === null || score === undefined) return 'bg-slate-100 text-slate-700 border-slate-200';
  if (score >= 0.95) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (score >= 0.90) return 'bg-blue-50 text-blue-700 border-blue-200';
  if (score >= 0.80) return 'bg-amber-50 text-amber-700 border-amber-200';
  return 'bg-rose-50 text-rose-700 border-rose-200';
}

export function getStatusBadgeConfig(status: DocumentStatus | string): {
  label: string;
  bgClass: string;
  textClass: string;
  borderClass: string;
  dotClass: string;
} {
  switch (status.toLowerCase()) {
    case 'completed':
      return {
        label: 'Completed',
        bgClass: 'bg-emerald-50',
        textClass: 'text-emerald-700',
        borderClass: 'border-emerald-200',
        dotClass: 'bg-emerald-500',
      };
    case 'processing':
      return {
        label: 'Processing',
        bgClass: 'bg-blue-50',
        textClass: 'text-blue-700',
        borderClass: 'border-blue-200',
        dotClass: 'bg-blue-500 animate-pulse',
      };
    case 'pending':
      return {
        label: 'Pending',
        bgClass: 'bg-amber-50',
        textClass: 'text-amber-700',
        borderClass: 'border-amber-200',
        dotClass: 'bg-amber-500',
      };
    case 'failed':
      return {
        label: 'Failed',
        bgClass: 'bg-rose-50',
        textClass: 'text-rose-700',
        borderClass: 'border-rose-200',
        dotClass: 'bg-rose-500',
      };
    case 'rejected':
      return {
        label: 'Rejected',
        bgClass: 'bg-slate-100',
        textClass: 'text-slate-700',
        borderClass: 'border-slate-300',
        dotClass: 'bg-slate-500',
      };
    default:
      return {
        label: status,
        bgClass: 'bg-slate-50',
        textClass: 'text-slate-600',
        borderClass: 'border-slate-200',
        dotClass: 'bg-slate-400',
      };
  }
}

export function formatTypeName(typeName: string | null | undefined): string {
  if (!typeName) return 'Unclassified';
  return typeName
    .split('_')
    .map(word => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(' ');
}
