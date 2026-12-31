import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import {
  Building,
  CheckCircle2,
  DollarSign,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { KPICard } from '@/components/common/KPICard';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { EmptyState } from '@/components/common/EmptyState';
import { DashboardAnalytics } from '@/types';
import { api } from '@/services/api';
import { formatCurrency } from '@/utils/formatters';
import { ACTIVE_BUSINESS_EVENT, getActiveBusinessId } from '@/utils/activeBusiness';

const CONFIDENCE_COLORS: Record<string, string> = {
  '95% - 100%': '#10b981',
  '90% - 94%': '#0284c7',
  '80% - 89%': '#f59e0b',
  '< 80%': '#ef4444',
};

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<DashboardAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);
  const [businessId, setBusinessId] = useState<number | undefined>(getActiveBusinessId());

  useEffect(() => {
    const onBusinessChange = (event: Event) => setBusinessId((event as CustomEvent<number>).detail);
    window.addEventListener(ACTIVE_BUSINESS_EVENT, onBusinessChange);
    return () => window.removeEventListener(ACTIVE_BUSINESS_EVENT, onBusinessChange);
  }, []);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setError('');
      try {
        const result = await api.getDashboardAnalytics(businessId);
        if (active) setData(result);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load analytics.');
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    const interval = window.setInterval(load, 30000);
    window.addEventListener('focus', load);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener('focus', load);
    };
  }, [refreshKey, businessId]);

  if (loading && !data) return <LoadingSpinner message="Loading business intelligence analytics..." />;
  if (!data && error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800" role="alert">
        <p className="font-semibold">Analytics could not be loaded</p>
        <p className="mt-1">{error}</p>
        <button onClick={() => { setLoading(true); setRefreshKey((key) => key + 1); }} className="mt-3 inline-flex items-center gap-2 font-semibold">
          <RefreshCw className="h-4 w-4" /> Retry
        </button>
      </div>
    );
  }
  if (!data) return null;

  const monthRows = data.monthly_activity.map((row) => ({
    month: row.month,
    documents: row.total_documents,
    invoices: row.invoices,
  }));

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Document Intelligence Analytics</h1>
          <p className="text-sm text-slate-500 mt-1">Real-time operational metrics across enterprises, documents, and suppliers.</p>
        </div>
        <button onClick={() => { setLoading(true); setRefreshKey((key) => key + 1); }} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">
          Analytics refresh failed: {error}. Showing the last loaded database values.
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard title="Completion Rate" value={`${data.success_rate.toFixed(1)}%`} subtitle={`${data.completed_documents} of ${data.total_documents} documents completed`} icon={CheckCircle2} iconBgColor="bg-emerald-50" iconColor="text-emerald-600" />
        <KPICard title="Approved Invoice Spend" value={formatCurrency(data.total_invoice_spend)} subtitle={`${data.invoice_count} structured invoices`} icon={DollarSign} iconBgColor="bg-blue-50" iconColor="text-blue-600" />
        <KPICard title="Average Confidence" value={`${(data.average_confidence_score * 100).toFixed(1)}%`} subtitle="Across documents with a confidence score" icon={ShieldCheck} iconBgColor="bg-sky-50" iconColor="text-sky-600" />
        <KPICard title="Suppliers" value={data.supplier_count} subtitle={`Across ${data.business_count} businesses`} icon={Building} iconBgColor="bg-amber-50" iconColor="text-amber-600" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Monthly Document Activity</h2>
          <p className="text-xs text-slate-500 mt-0.5 mb-6">Six-month view calculated from upload dates</p>
          {monthRows.length === 0 ? <EmptyState title="No monthly activity" description="Documents will appear here after uploads are recorded." /> : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthRows} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <XAxis dataKey="month" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', border: 'none', borderRadius: '8px', color: '#fff', fontSize: '12px' }} />
                  <Bar dataKey="documents" name="Documents" fill="#0284c7" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="invoices" name="Invoices" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Approved Invoice Spend by Supplier</h2>
          <p className="text-xs text-slate-500 mt-0.5 mb-6">Supplier totals are joined to structured invoices</p>
          {data.supplier_spend.length === 0 ? <EmptyState title="No invoice spend yet" description="Approved invoices with amounts will appear here." /> : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.supplier_spend} layout="vertical" margin={{ top: 0, right: 10, left: 35, bottom: 0 }}>
                  <XAxis type="number" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis dataKey="supplier_name" type="category" stroke="#94a3b8" fontSize={10} tickLine={false} width={135} />
                  <Tooltip formatter={(value: number) => formatCurrency(Number(value))} contentStyle={{ backgroundColor: '#0f172a', border: 'none', borderRadius: '8px', color: '#fff', fontSize: '12px' }} />
                  <Bar dataKey="spend" name="Spend" fill="#059669" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900 mb-1">Business Document Distribution</h2>
          <p className="text-xs text-slate-500 mb-6">Document counts and approved invoice spend by business</p>
          {data.business_summary.length === 0 ? <EmptyState title="No businesses found" /> : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200"><tr><th className="py-3 px-4">Business</th><th className="py-3 px-4 text-center">Documents</th><th className="py-3 px-4 text-right">Invoice Spend</th></tr></thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {data.business_summary.map((business) => (
                    <tr key={business.business_id} className="hover:bg-slate-50/60">
                      <td className="py-3.5 px-4 font-bold text-slate-900">{business.business_name}</td>
                      <td className="py-3.5 px-4 text-center font-mono">{business.document_count}</td>
                      <td className="py-3.5 px-4 text-right font-mono font-semibold">{formatCurrency(business.invoice_spend)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Confidence Distribution</h2>
          <p className="text-xs text-slate-500 mt-0.5">Confidence scores stored in document records</p>
          <div className="space-y-4 my-auto py-5">
            {data.confidence_distribution.map((bucket) => (
              <div key={bucket.range} className="space-y-1.5">
                <div className="flex justify-between text-xs font-medium"><span>{bucket.range}</span><span className="font-bold">{bucket.count} docs</span></div>
                <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden"><div className="h-full rounded-full" style={{ width: `${data.total_documents ? (bucket.count / data.total_documents) * 100 : 0}%`, backgroundColor: CONFIDENCE_COLORS[bucket.range] || '#94a3b8' }} /></div>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-slate-400 border-t border-slate-100 pt-3">Buckets include only documents with a stored confidence score.</p>
        </div>
      </div>
    </div>
  );
};
