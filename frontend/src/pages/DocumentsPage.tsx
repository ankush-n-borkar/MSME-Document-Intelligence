import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Search,
  Eye,
  CheckSquare,
  Trash2,
  FileText,
  ArrowUpDown,
  Plus,
  RefreshCw,
  Archive,
  ArchiveRestore,
  Loader2,
} from 'lucide-react';
import { api } from '@/services/api';
import { Business, DocumentItem } from '@/types';
import { StatusBadge } from '@/components/common/StatusBadge';
import { ConfidenceBadge } from '@/components/common/ConfidenceBadge';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { EmptyState } from '@/components/common/EmptyState';
import { formatDate, formatTypeName, formatCurrency } from '@/utils/formatters';
import { AlertType, Notification } from '@/components/common/Notification';

export const DocumentsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [totalRecords, setTotalRecords] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [actionNotification, setActionNotification] = useState<{
    type: AlertType;
    title: string;
    message?: string;
  } | null>(null);
  const [reprocessingStatus, setReprocessingStatus] = useState<{
    documentId: number;
    progress: number;
    message: string;
  } | null>(null);
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // Filters & Search
  const [searchTerm, setSearchTerm] = useState(searchParams.get('search') || '');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [businessFilter, setBusinessFilter] = useState<string>('all');
  const [archiveView, setArchiveView] = useState<'active' | 'archived'>('active');

  // Sorting
  const [sortField, setSortField] = useState<'id' | 'date' | 'confidence' | 'name'>('date');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  // Pagination
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  useEffect(() => {
    let active = true;
    api.getBusinesses().then((rows) => { if (active) setBusinesses(rows); }).catch((err) => {
      if (active) setLoadError(err instanceof Error ? err.message : 'Unable to load businesses.');
    });
    return () => { active = false; };
  }, []);

  const fetchDocuments = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    const archived = archiveView === 'archived';
    const filters = {
      status: statusFilter === 'all' ? undefined : statusFilter,
      type_name: typeFilter === 'all' ? undefined : typeFilter,
      business_id: businessFilter === 'all' ? undefined : Number(businessFilter),
      search: searchTerm.trim() || undefined,
      archived,
    };
    try {
      const [rows, count] = await Promise.all([
        api.getDocuments({
          ...filters,
          sort_by: sortField,
          sort_order: sortOrder,
          limit: pageSize,
          offset: (currentPage - 1) * pageSize,
        }),
        api.getDocumentCount(filters),
      ]);
      if (isMountedRef.current) {
        setDocuments(rows);
        setTotalRecords(count.total);
      }
    } catch (err) {
      if (isMountedRef.current) {
        setLoadError(err instanceof Error ? err.message : 'Unable to load documents.');
      }
    } finally {
      if (isMountedRef.current) setLoading(false);
    }
  }, [searchTerm, statusFilter, typeFilter, businessFilter, archiveView, sortField, sortOrder, currentPage]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      fetchDocuments();
    }, searchTerm ? 250 : 0);
    return () => { window.clearTimeout(timer); };
  }, [fetchDocuments, searchTerm]);

  const handleDelete = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    setActionNotification(null);
    if (!window.confirm(`Are you sure you want to permanently delete unconfirmed document #${id}?`)) {
      return;
    }
    try {
      await api.deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.document_id !== id));
      setTotalRecords((prev) => Math.max(0, prev - 1));
      setActionNotification({
        type: 'success',
        title: 'Document Deleted',
        message: `Document #${id} and its associated OCR snapshots were deleted.`,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete document.';
      const isRestricted = message.toLowerCase().includes('deletion restricted') || message.toLowerCase().includes('confirmed');
      setActionNotification({
        type: isRestricted ? 'warning' : 'error',
        title: isRestricted ? 'Deletion restricted' : 'Failed to delete document',
        message,
      });
    }
  };

  const handleArchive = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    setActionNotification(null);
    try {
      await api.archiveDocument(id);
      setDocuments((prev) => prev.filter((d) => d.document_id !== id));
      setTotalRecords((prev) => Math.max(0, prev - 1));
      setActionNotification({
        type: 'success',
        title: 'Document Archived',
        message: `Document #${id} was moved to Archived Documents. Confirmed business records remain intact.`,
      });
    } catch (err) {
      setActionNotification({
        type: 'error',
        title: 'Archive Failed',
        message: err instanceof Error ? err.message : 'Unable to archive document.',
      });
    }
  };

  const handleRestore = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    setActionNotification(null);
    try {
      await api.restoreDocument(id);
      setDocuments((prev) => prev.filter((d) => d.document_id !== id));
      setTotalRecords((prev) => Math.max(0, prev - 1));
      setActionNotification({
        type: 'success',
        title: 'Document Restored',
        message: `Document #${id} was restored to Active Documents.`,
      });
    } catch (err) {
      setActionNotification({
        type: 'error',
        title: 'Restore Failed',
        message: err instanceof Error ? err.message : 'Unable to restore document.',
      });
    }
  };

  const handleReprocess = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    setActionNotification(null);
    setReprocessingStatus({
      documentId: id,
      progress: 10,
      message: 'Queuing document for OCR and extraction reprocessing...',
    });
    try {
      const initial = await api.reprocessDocument(id, true);
      if (initial.status === 'processing') {
        const startedAt = Date.now();
        while (isMountedRef.current) {
          if (Date.now() - startedAt > 5 * 60 * 1000) {
            throw new Error('Reprocessing timed out while waiting for backend status.');
          }
          await new Promise((resolve) => window.setTimeout(resolve, 750));
          if (!isMountedRef.current) return;

          const statusRes = await api.getDocumentProcessingStatus(id);
          setReprocessingStatus({
            documentId: id,
            progress: statusRes.progress,
            message: statusRes.message,
          });
          if (statusRes.stage === 'failed' || statusRes.status === 'failed') {
            throw new Error(statusRes.error || statusRes.message || 'Reprocessing failed.');
          }
          if (statusRes.status !== 'processing' && statusRes.stage === 'completed') {
            setActionNotification({
              type: 'success',
              title: `Document #${id} Reprocessed`,
              message: statusRes.message,
            });
            break;
          }
        }
      } else {
        setActionNotification({
          type: 'success',
          title: `Document #${id} Reprocessed`,
          message: initial.message,
        });
      }
      await fetchDocuments();
    } catch (err) {
      if (isMountedRef.current) {
        setActionNotification({
          type: 'error',
          title: `Reprocessing Failed (#${id})`,
          message: err instanceof Error ? err.message : 'Unable to reprocess document.',
        });
      }
    } finally {
      if (isMountedRef.current) setReprocessingStatus(null);
    }
  };
  const totalPages = Math.max(1, Math.ceil(totalRecords / pageSize));
  const paginatedDocs = documents;

  const toggleSort = (field: 'id' | 'date' | 'confidence' | 'name') => {
    if (sortField === field) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortOrder('desc');
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Document Management</h1>
          <p className="text-sm text-slate-500 mt-1">
            Search, filter, inspect and review all business documents stored in PostgreSQL.
          </p>
        </div>
        <button
          onClick={() => navigate('/upload')}
          className="inline-flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white text-sm font-semibold rounded-lg shadow-sm transition-colors"
        >
          <Plus className="w-4 h-4" />
          Upload Document
        </button>
      </div>

      {loadError && (
        <Notification
          type="error"
          title="Document data could not be loaded"
          message={loadError}
          onClose={() => setLoadError('')}
        />
      )}

      {actionNotification && (
        <Notification
          type={actionNotification.type}
          title={actionNotification.title}
          message={actionNotification.message}
          onClose={() => setActionNotification(null)}
        />
      )}

      {reprocessingStatus && (
        <div className="bg-white rounded-xl border border-primary-200 p-4 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-slate-700">
            <span className="flex items-center gap-2">
              <Loader2 className="w-4 h-4 text-primary-600 animate-spin" />
              Reprocessing Document #{reprocessingStatus.documentId}: {reprocessingStatus.message}
            </span>
            <span className="font-mono text-primary-700">{reprocessingStatus.progress}%</span>
          </div>
          <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-primary-600 transition-all duration-300"
              style={{ width: `${reprocessingStatus.progress}%` }}
            />
          </div>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white rounded-xl border border-slate-200/90 p-4 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row gap-3">
          {/* Search Box */}
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              placeholder="Search by file name, document ID, enterprise, or type..."
              className="w-full pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500"
            />
          </div>

          {/* Archive View Filter */}
          <select
            value={archiveView}
            onChange={(e) => {
              setArchiveView(e.target.value as 'active' | 'archived');
              setCurrentPage(1);
            }}
            aria-label="Archive View"
            className="bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700 py-2 px-3 focus:outline-none focus:border-primary-500 font-medium"
          >
            <option value="active">Active Documents</option>
            <option value="archived">Archived Documents</option>
          </select>

          {/* Status Filter */}
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700 py-2 px-3 focus:outline-none focus:border-primary-500"
          >
            <option value="all">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="pending">Pending</option>
            <option value="processing">Processing</option>
            <option value="failed">Failed / Rejected</option>
          </select>

          {/* Type Filter */}
          <select
            value={typeFilter}
            onChange={(e) => {
              setTypeFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700 py-2 px-3 focus:outline-none focus:border-primary-500"
          >
            <option value="all">All Document Types</option>
            <option value="invoice">Tax Invoice</option>
            <option value="purchase_order">Purchase Order</option>
            <option value="delivery_challan">Delivery Challan</option>
            <option value="quotation">Price Quotation</option>
            <option value="receipt">Payment Receipt</option>
          </select>

          {/* Business Filter */}
          <select
            value={businessFilter}
            onChange={(e) => {
              setBusinessFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-700 py-2 px-3 focus:outline-none focus:border-primary-500"
          >
            <option value="all">All Enterprises</option>
            {businesses.map((business) => (
              <option key={business.business_id} value={business.business_id}>{business.business_name}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Main Table */}
      {loading ? (
        <LoadingSpinner message="Querying PostgreSQL documents registry..." />
      ) : paginatedDocs.length === 0 ? (
        <EmptyState
          title="No documents matching criteria"
          description="Try clearing your filters or upload a new business document."
          actionText="Upload Document"
          onAction={() => navigate('/upload')}
        />
      ) : (
        <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200 select-none">
                <tr>
                  <th
                    className="py-3 px-6 cursor-pointer hover:bg-slate-100/70"
                    onClick={() => toggleSort('id')}
                  >
                    <div className="flex items-center gap-1">
                      ID <ArrowUpDown className="w-3 h-3 text-slate-400" />
                    </div>
                  </th>
                  <th
                    className="py-3 px-6 cursor-pointer hover:bg-slate-100/70"
                    onClick={() => toggleSort('name')}
                  >
                    <div className="flex items-center gap-1">
                      File Name <ArrowUpDown className="w-3 h-3 text-slate-400" />
                    </div>
                  </th>
                  <th className="py-3 px-6">Type</th>
                  <th
                    className="py-3 px-6 cursor-pointer hover:bg-slate-100/70"
                    onClick={() => toggleSort('date')}
                  >
                    <div className="flex items-center gap-1">
                      Uploaded Date <ArrowUpDown className="w-3 h-3 text-slate-400" />
                    </div>
                  </th>
                  <th className="py-3 px-6">Enterprise</th>
                  <th className="py-3 px-6">Uploaded By</th>
                  <th className="py-3 px-6">Status</th>
                  <th
                    className="py-3 px-6 cursor-pointer hover:bg-slate-100/70"
                    onClick={() => toggleSort('confidence')}
                  >
                    <div className="flex items-center gap-1">
                      Confidence <ArrowUpDown className="w-3 h-3 text-slate-400" />
                    </div>
                  </th>
                  <th className="py-3 px-6 text-right">Amount</th>
                  <th className="py-3 px-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {paginatedDocs.map((doc) => (
                  <tr
                    key={doc.document_id}
                    onClick={() => navigate(`/documents/${doc.document_id}`)}
                    className="hover:bg-slate-50/70 cursor-pointer transition-colors"
                  >
                    <td className="py-3.5 px-6 font-mono font-medium text-slate-500">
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
                    <td className="py-3.5 px-6 text-slate-500 whitespace-nowrap">
                      {formatDate(doc.upload_date)}
                    </td>
                    <td className="py-3.5 px-6 text-slate-600 truncate max-w-[160px]">
                      {doc.business_name || '—'}
                    </td>
                    <td className="py-3.5 px-6 text-slate-500">{doc.uploaded_by || '—'}</td>
                    <td className="py-3.5 px-6">
                      <StatusBadge status={doc.status} size="sm" />
                    </td>
                    <td className="py-3.5 px-6">
                      <ConfidenceBadge score={doc.confidence_score} showBar={true} />
                    </td>
                    <td className="py-3.5 px-6 text-right font-mono whitespace-nowrap">{formatCurrency(doc.total_amount)}</td>
                    <td className="py-3.5 px-6 text-right whitespace-nowrap">
                      <div className="flex items-center justify-end gap-2" onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() => navigate(`/documents/${doc.document_id}`)}
                          title="View Details"
                          className="p-1 text-slate-400 hover:text-primary-600 transition-colors"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => navigate(`/review?document_id=${doc.document_id}`)}
                          title="Review Fields"
                          className="p-1 text-slate-400 hover:text-emerald-600 transition-colors"
                        >
                          <CheckSquare className="w-4 h-4" />
                        </button>
                        <button
                          onClick={(e) => handleReprocess(doc.document_id, e)}
                          disabled={reprocessingStatus?.documentId === doc.document_id}
                          title="Reprocess Document (Re-run OCR & Extraction)"
                          className="p-1 text-slate-400 hover:text-primary-600 disabled:opacity-40 transition-colors"
                        >
                          <RefreshCw
                            className={`w-4 h-4 ${reprocessingStatus?.documentId === doc.document_id ? 'animate-spin text-primary-600' : ''}`}
                          />
                        </button>
                        {archiveView === 'archived' || doc.is_archived ? (
                          <button
                            onClick={(e) => handleRestore(doc.document_id, e)}
                            title="Restore Archived Document"
                            className="p-1 text-slate-400 hover:text-emerald-600 transition-colors"
                          >
                            <ArchiveRestore className="w-4 h-4" />
                          </button>
                        ) : (
                          <button
                            onClick={(e) => handleArchive(doc.document_id, e)}
                            title="Archive Document"
                            className="p-1 text-slate-400 hover:text-amber-600 transition-colors"
                          >
                            <Archive className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          onClick={(e) => handleDelete(doc.document_id, e)}
                          title="Delete Unconfirmed Document"
                          className="p-1 text-slate-400 hover:text-rose-600 transition-colors"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination bar */}
          <div className="p-4 border-t border-slate-200 bg-slate-50/50 flex items-center justify-between text-xs text-slate-500">
            <span>
              Showing {totalRecords === 0 ? 0 : (currentPage - 1) * pageSize + 1} to{' '}
              {Math.min(currentPage * pageSize, totalRecords)} of {totalRecords} documents
            </span>
            <div className="flex items-center gap-1">
              <button
                disabled={currentPage === 1}
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                className="px-2.5 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed font-medium"
              >
                Previous
              </button>
              <span className="px-3 py-1 font-semibold text-slate-700">
                Page {currentPage} of {totalPages}
              </span>
              <button
                disabled={currentPage === totalPages}
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                className="px-2.5 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed font-medium"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
