import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Files,
  FileCheck2,
  FileSpreadsheet,
  Truck,
  Clock,
  AlertOctagon,
  ArrowRight,
  FileText,
  UploadCloud,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import { api } from '@/services/api';
import { DashboardAnalytics, DashboardStatistics, RecentDocument } from '@/types';
import { KPICard } from '@/components/common/KPICard';
import { StatusBadge } from '@/components/common/StatusBadge';
import { ConfidenceBadge } from '@/components/common/ConfidenceBadge';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { formatDate, formatCurrency, formatTypeName } from '@/utils/formatters';
import { EmptyState } from '@/components/common/EmptyState';
import { ACTIVE_BUSINESS_EVENT, getActiveBusinessId } from '@/utils/activeBusiness';

const TYPE_COLORS: Record<string, string> = {
  invoice: '#0284c7', // sky-600
  purchase_order: '#059669', // emerald-600
  delivery_challan: '#d97706', // amber-600
  quotation: '#6366f1', // indigo-500
  receipt: '#8b5cf6', // purple-500
};

const STATUS_COLORS: Record<string, string> = {
  completed: '#10b981',
  pending: '#f59e0b',
  processing: '#3b82f6',
  failed: '#ef4444',
};

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [stats, setStats] = useState<DashboardStatistics | null>(null);
  const [recentDocs, setRecentDocs] = useState<RecentDocument[]>([]);
  const [analytics, setAnalytics] = useState<DashboardAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [businessId, setBusinessId] = useState<number | undefined>(getActiveBusinessId());

  useEffect(() => {
    const onBusinessChange = (event: Event) => {
      setBusinessId((event as CustomEvent<number>).detail);
    };
    window.addEventListener(ACTIVE_BUSINESS_EVENT, onBusinessChange);
    return () => window.removeEventListener(ACTIVE_BUSINESS_EVENT, onBusinessChange);
  }, []);

  useEffect(() => {
    let active = true;
    async function loadData() {
      setError('');
      try {
        const [statsData, recentData, analyticsData] = await Promise.all([
          api.getDashboardStatistics(businessId),
          api.getRecentDocuments(8, businessId),
          api.getDashboardAnalytics(businessId),
        ]);
        if (!active) return;
        setStats(statsData);
        setRecentDocs(recentData);
        setAnalytics(analyticsData);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load dashboard data.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadData();
    const refresh = () => loadData();
    const interval = window.setInterval(refresh, 30000);
    window.addEventListener('focus', refresh);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener('focus', refresh);
    };
  }, [businessId]);

  if (loading && !stats) {
    return <LoadingSpinner message="Loading intelligence dashboard..." />;
  }

  if (error && !stats) {
    return (
      <div className="max-w-7xl mx-auto rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800" role="alert">
        <p className="font-semibold">Dashboard data could not be loaded</p>
        <p className="mt-1">{error}</p>
        <button onClick={() => window.location.reload()} className="mt-3 inline-flex items-center gap-2 font-semibold">
          <RefreshCw className="h-4 w-4" /> Retry
        </button>
      </div>
    );
  }

  if (!stats) return null;

  const monthlyData = (analytics?.monthly_activity || []).map((row) => ({
    month: row.month,
    documents: row.total_documents,
    invoices: row.invoices,
  }));

  const pieTypeData = stats.documents_by_type.map((t) => ({
    name: formatTypeName(t.type_name),
    rawName: t.type_name,
    value: t.count,
  }));

  const pieStatusData = stats.documents_by_status.map((item) => ({
    name: item.status,
    value: item.count,
  }));
  const reviewStatusData = stats.documents_by_review_status;

  const pendingCount = stats.documents_by_status.find((s) => s.status === 'pending')?.count || 0;
  const failedCount = stats.documents_by_status.find((s) => s.status === 'failed')?.count || 0;

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">
          Dashboard refresh failed: {error}. Showing the last loaded database values.
        </div>
      )}
      {/* Page Title & Intro */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Document Intelligence Overview
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Real-time optical extraction, relational integrity, and document lifecycle analytics.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/upload')}
            className="inline-flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white text-sm font-semibold rounded-lg shadow-sm transition-colors"
          >
            <UploadCloud className="w-4 h-4" />
            Upload New File
          </button>
        </div>
      </div>

      {/* KPI Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <KPICard
          title="Total Documents"
          value={stats.total_documents}
          subtitle="Processed in database"
          icon={Files}
          iconBgColor="bg-blue-50"
          iconColor="text-blue-600"
        />
        <KPICard
          title="Tax Invoices"
          value={stats.total_invoices}
          subtitle="Verified & itemized"
          icon={FileCheck2}
          iconBgColor="bg-sky-50"
          iconColor="text-sky-600"
        />
        <KPICard
          title="Purchase Orders"
          value={stats.total_purchase_orders}
          subtitle="Procurement orders"
          icon={FileSpreadsheet}
          iconBgColor="bg-emerald-50"
          iconColor="text-emerald-600"
        />
        <KPICard
          title="Delivery Challans"
          value={stats.total_delivery_challans}
          subtitle="Dispatch transit logs"
          icon={Truck}
          iconBgColor="bg-amber-50"
          iconColor="text-amber-600"
        />
        <KPICard
          title="Awaiting Review"
          value={pendingCount}
          subtitle="Requires attention"
          icon={Clock}
          iconBgColor="bg-amber-50"
          iconColor="text-amber-600"
          badge={pendingCount > 0 ? { text: `${pendingCount} action${pendingCount === 1 ? '' : 's'} required`, type: 'warning' } : undefined}
        />
        <KPICard
          title="Failures"
          value={failedCount}
          subtitle="Unreadable scans"
          icon={AlertOctagon}
          iconBgColor="bg-rose-50"
          iconColor="text-rose-600"
          badge={failedCount > 0 ? { text: `${failedCount} issue${failedCount === 1 ? '' : 's'}`, type: 'negative' } : undefined}
        />
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Monthly Uploads Chart */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200/80 p-6 shadow-sm">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-base font-bold text-slate-900">Document Upload Activity</h2>
              <p className="text-xs text-slate-500 mt-0.5">Monthly distribution of incoming business files</p>
            </div>
            <div className="flex items-center gap-2 text-xs font-semibold text-sky-700 bg-sky-50 px-2.5 py-1 rounded-full">
              <span>PostgreSQL live data</span>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthlyData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <XAxis dataKey="month" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: 'none',
                    borderRadius: '8px',
                    color: '#fff',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="documents" name="Total Documents" fill="#0284c7" radius={[4, 4, 0, 0]} />
                <Bar dataKey="invoices" name="Invoices" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Type Distribution Donut Chart */}
        <div className="bg-white rounded-xl border border-slate-200/80 p-6 shadow-sm flex flex-col justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">Document Classification</h2>
            <p className="text-xs text-slate-500 mt-0.5">Breakdown by document category</p>
          </div>
          <div className="h-56 w-full my-auto">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={pieTypeData}
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={80}
                  paddingAngle={3}
                  dataKey="value"
                >
                  {pieTypeData.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={TYPE_COLORS[entry.rawName] || '#94a3b8'}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: 'none',
                    borderRadius: '8px',
                    color: '#fff',
                    fontSize: '12px',
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-2 gap-2 text-[11px] pt-2 border-t border-slate-100">
            {pieTypeData.map((item) => (
              <div key={item.name} className="flex items-center gap-1.5 text-slate-600">
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0"
                  style={{ backgroundColor: TYPE_COLORS[item.rawName] || '#94a3b8' }}
                />
                <span className="truncate">{item.name}:</span>
                <span className="font-bold text-slate-900 ml-auto">{item.value}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200/80 p-6 shadow-sm flex flex-col">
          <div>
            <h2 className="text-base font-bold text-slate-900">Processing Status</h2>
            <p className="text-xs text-slate-500 mt-0.5">Current PostgreSQL document states</p>
          </div>
          {pieStatusData.length === 0 ? <p className="py-10 text-center text-xs text-slate-500">No documents recorded.</p> : (
            <>
              <div className="h-44 w-full mt-2">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={pieStatusData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={42} outerRadius={68} paddingAngle={2}>
                      {pieStatusData.map((item) => <Cell key={item.name} fill={STATUS_COLORS[item.name] || '#94a3b8'} />)}
                    </Pie>
                    <Tooltip />
                    <Legend formatter={(value) => String(value).replace('_', ' ')} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="border-t border-slate-100 pt-2 text-[11px] text-slate-500">
                {reviewStatusData.map((item) => (
                  <span key={item.status} className="mr-2 inline-block capitalize">
                    {item.status.replace(/_/g, ' ')}: <strong>{item.count}</strong>
                  </span>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Recent Documents Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-6 border-b border-slate-200/80 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">Recent Documents</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Latest business records uploaded and processed through the pipeline
            </p>
          </div>
          <button
            onClick={() => navigate('/documents')}
            className="text-xs font-semibold text-primary-600 hover:text-primary-700 flex items-center gap-1 transition-colors"
          >
            View all documents
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/80 text-slate-600 font-semibold border-b border-slate-200">
              <tr>
                <th className="py-3 px-6">Document ID</th>
                <th className="py-3 px-6">File Name</th>
                <th className="py-3 px-6">Type</th>
                <th className="py-3 px-6">Business</th>
                <th className="py-3 px-6">Uploaded Date</th>
                <th className="py-3 px-6">Status</th>
                <th className="py-3 px-6">Confidence</th>
                <th className="py-3 px-6 text-right">Amount</th>
                <th className="py-3 px-6 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {recentDocs.map((doc) => (
                <tr key={doc.document_id} className="hover:bg-slate-50/60 transition-colors">
                  <td className="py-3.5 px-6 font-mono text-slate-500">
                    #{doc.document_id.toString().padStart(4, '0')}
                  </td>
                  <td className="py-3.5 px-6 font-medium text-slate-900 flex items-center gap-2">
                    <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                    <span className="truncate max-w-[200px]" title={doc.file_name}>
                      {doc.file_name}
                    </span>
                  </td>
                  <td className="py-3.5 px-6">
                    <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-slate-100 text-slate-700">
                      {formatTypeName(doc.type_name)}
                    </span>
                  </td>
                  <td className="py-3.5 px-6 text-slate-600 truncate max-w-[180px]">
                    {doc.business_name || '—'}
                  </td>
                  <td className="py-3.5 px-6 text-slate-500 whitespace-nowrap">
                    {formatDate(doc.upload_date)}
                  </td>
                  <td className="py-3.5 px-6">
                    <StatusBadge status={doc.status} size="sm" />
                  </td>
                  <td className="py-3.5 px-6">
                    <ConfidenceBadge score={doc.confidence_score} showBar={true} />
                  </td>
                  <td className="py-3.5 px-6 text-right font-medium font-mono text-slate-900 whitespace-nowrap">
                    {formatCurrency(doc.total_amount)}
                  </td>
                  <td className="py-3.5 px-6 text-right">
                    <button
                      onClick={() => navigate(`/documents/${doc.document_id}`)}
                      className="text-primary-600 hover:text-primary-800 font-semibold text-xs transition-colors"
                    >
                      View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {recentDocs.length === 0 && (
            <EmptyState title="No documents yet" description="Uploaded documents will appear here after they are saved." />
          )}
        </div>
      </div>
    </div>
  );
};
