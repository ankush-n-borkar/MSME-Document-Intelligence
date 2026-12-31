import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  FileText,
  Calendar,
  Building,
  User,
  ShieldCheck,
  CheckCircle,
  XCircle,
  Eye,
  History,
  Activity,
  Layers,
  Sparkles,
  AlertTriangle,
} from 'lucide-react';
import { api } from '@/services/api';
import {
  DocumentItem,
  ExtractionListResponse,
  DocumentVersion,
  ProcessingLog,
} from '@/types';
import { StatusBadge } from '@/components/common/StatusBadge';
import { ConfidenceBadge } from '@/components/common/ConfidenceBadge';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { DocumentPreviewModal } from '@/components/common/DocumentPreviewModal';
import { Notification } from '@/components/common/Notification';
import { formatDate, formatDateTime, formatTypeName } from '@/utils/formatters';

export const DocumentDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const docId = Number(id);

  const [document, setDocument] = useState<DocumentItem | null>(null);
  const [extractions, setExtractions] = useState<ExtractionListResponse | null>(null);
  const [versions, setVersions] = useState<DocumentVersion[]>([]);
  const [logs, setLogs] = useState<ProcessingLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [previewOpen, setPreviewOpen] = useState(false);

  useEffect(() => {
    async function fetchAll() {
      if (!docId) return;
      setLoading(true);
      setError('');
      try {
        const [docData, extData, verData, logData] = await Promise.all([
          api.getDocument(docId),
          api.getDocumentExtractions(docId),
          api.getDocumentVersions(docId),
          api.getDocumentProcessingLogs(docId),
        ]);
        setDocument(docData);
        setExtractions(extData);
        setVersions(verData);
        setLogs(logData);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load document details.');
      } finally {
        setLoading(false);
      }
    }
    fetchAll();
  }, [docId]);

  const handleApprove = async () => {
    if (!document) return;
    try {
      await api.approveDocument(document.document_id, 'Approved via Document Details view');
      setDocument({ ...document, status: 'completed' });
      alert('Document status updated to Completed!');
    } catch {
      alert('Failed to approve document');
    }
  };

  const handleReject = async () => {
    if (!document) return;
    const reason = prompt('Please enter a rejection reason:');
    if (!reason) return;
    try {
      await api.rejectDocument(document.document_id, reason);
      setDocument({ ...document, status: 'failed' });
      alert('Document status updated to Rejected.');
    } catch {
      alert('Failed to reject document');
    }
  };

  if (loading) {
    return <LoadingSpinner message="Retrieving document, OCR transcript, and version snapshots..." />;
  }

  if (!document && error) {
    return <div className="max-w-3xl mx-auto"><Notification type="error" title="Document details unavailable" message={error} /></div>;
  }
  if (!document) return null;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Top Breadcrumb & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <button
          onClick={() => navigate('/documents')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Documents
        </button>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setPreviewOpen(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-lg shadow-sm transition-colors"
          >
            <Eye className="w-3.5 h-3.5 text-primary-600" />
            Inspect OCR Text & JSON
          </button>
          <button
            onClick={() => navigate(`/review?document_id=${document.document_id}`)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Review & Edit Fields
          </button>
          {document.status !== 'completed' && (
            <button
              onClick={handleApprove}
              className="inline-flex items-center gap-1 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
            >
              <CheckCircle className="w-3.5 h-3.5" />
              Approve
            </button>
          )}
          {document.status !== 'rejected' && (
            <button
              onClick={handleReject}
              className="inline-flex items-center gap-1 px-3 py-1.5 border border-rose-300 text-rose-600 hover:bg-rose-50 text-xs font-semibold rounded-lg transition-colors"
            >
              <XCircle className="w-3.5 h-3.5" />
              Reject
            </button>
          )}
        </div>
      </div>

      {/* Main Grid: Document Metadata + Extracted Fields */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Metadata & Summary */}
        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-primary-700 bg-primary-50 px-2 py-0.5 rounded">
                  {formatTypeName(document.type_name)}
                </span>
                <h2 className="text-lg font-bold text-slate-900 mt-2">{document.file_name}</h2>
                <p className="text-xs text-slate-500 font-mono mt-0.5">
                  ID: #{document.document_id.toString().padStart(6, '0')}
                </p>
              </div>
              <StatusBadge status={document.status} />
            </div>

            <div className="pt-4 border-t border-slate-100 space-y-3 text-xs">
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-1.5 text-slate-400">
                  <Building className="w-3.5 h-3.5" /> Business
                </span>
                <span className="font-semibold text-slate-800">{document.business_name || '—'}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-1.5 text-slate-400">
                  <User className="w-3.5 h-3.5" /> Uploaded By
                </span>
                <span className="font-medium text-slate-800">{document.uploaded_by || '—'}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-1.5 text-slate-400">
                  <Calendar className="w-3.5 h-3.5" /> Upload Date
                </span>
                <span className="text-slate-800">{formatDate(document.upload_date)}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-1.5 text-slate-400">
                  <ShieldCheck className="w-3.5 h-3.5" /> AI Confidence
                </span>
                <ConfidenceBadge score={document.confidence_score} showBar={true} />
              </div>
            </div>
          </div>

          {/* MongoDB Version History Panel */}
          <div className="bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <History className="w-4 h-4 text-primary-600" />
                MongoDB Version Snapshots
              </h3>
              <span className="text-[11px] font-mono text-slate-400">{versions.length} versions</span>
            </div>

            <div className="space-y-3">
              {versions.map((ver) => (
                <div
                  key={ver.version_id}
                  className="p-3 rounded-lg border border-slate-100 bg-slate-50 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-800">Version {ver.version_no}</span>
                    <span className="text-[11px] text-slate-400">{formatDate(ver.created_at)}</span>
                  </div>
                  <p className="text-[11px] text-slate-500 truncate" title={ver.file_path}>
                    {ver.file_path}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Column: Normalized Extracted Fields + Processing Logs */}
        <div className="lg:col-span-2 space-y-6">
          {/* Validation Warnings Banner (when low confidence or discrepancies exist) */}
          {extractions?.validation_warnings && extractions.validation_warnings.length > 0 && (
            <div className="bg-amber-50/90 rounded-xl border border-amber-200 p-5 shadow-sm space-y-2">
              <h3 className="text-sm font-bold text-amber-900 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                Validation Warnings & Human Review Alerts ({extractions.validation_warnings.length})
              </h3>
              <ul className="space-y-1.5 text-xs text-amber-800">
                {extractions.validation_warnings.map((w, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <span className="font-mono text-[10px] uppercase px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 font-bold mt-0.5">
                      {w.severity}
                    </span>
                    <span>
                      {w.field_name ? <strong className="font-mono">{w.field_name}: </strong> : null}
                      {w.message}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Extracted Fields Table (PostgreSQL) */}
          <div className="bg-white rounded-xl border border-slate-200/90 shadow-sm overflow-hidden">
            <div className="p-6 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Layers className="w-4 h-4 text-primary-600" />
                  PostgreSQL Normalized Fields (extracted_data)
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Structured key-value pairs stored in relational database
                </p>
              </div>
              <button
                onClick={() => navigate(`/review?document_id=${document.document_id}`)}
                className="text-xs font-semibold text-primary-600 hover:text-primary-800 transition-colors"
              >
                Edit Fields
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="py-3 px-6">Field Name</th>
                    <th className="py-3 px-6">Extracted Value</th>
                    <th className="py-3 px-6">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {extractions?.fields.map((f, i) => (
                    <tr key={i} className="hover:bg-slate-50/60">
                      <td className="py-3 px-6 font-mono font-medium text-slate-800">{f.field_name}</td>
                      <td className="py-3 px-6 font-medium text-slate-900">{f.field_value || '—'}</td>
                      <td className="py-3 px-6">
                        <ConfidenceBadge score={f.confidence_score} showBar={true} />
                      </td>
                    </tr>
                  ))}
                  {(!extractions || extractions.fields.length === 0) && (
                    <tr>
                      <td colSpan={3} className="py-6 text-center text-slate-400">
                        No extracted fields recorded for this document.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Extracted Line Items (PostgreSQL document_item / MongoDB) */}
          {extractions?.line_items && extractions.line_items.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200/90 shadow-sm overflow-hidden">
              <div className="p-6 border-b border-slate-200">
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <FileText className="w-4 h-4 text-primary-600" />
                  Extracted Line Items (document_item)
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Itemized rows parsed by AI pipeline prior to final typed-table promotion
                </p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                    <tr>
                      <th className="py-3 px-6">Description</th>
                      <th className="py-3 px-4 text-right">Qty</th>
                      <th className="py-3 px-4 text-right">Unit Price</th>
                      <th className="py-3 px-6 text-right">Tax</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {extractions.line_items.map((item, idx) => (
                      <tr key={idx} className="hover:bg-slate-50/60">
                        <td className="py-3 px-6 font-medium text-slate-900">{item.description}</td>
                        <td className="py-3 px-4 text-right font-mono">{item.quantity ?? '—'}</td>
                        <td className="py-3 px-4 text-right font-mono">
                          {item.unit_price !== null && item.unit_price !== undefined
                            ? Number(item.unit_price).toFixed(2)
                            : '—'}
                        </td>
                        <td className="py-3 px-6 text-right font-mono">
                          {Number(item.tax_amount ?? 0).toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Processing Logs Timeline (MongoDB) */}
          <div className="bg-white rounded-xl border border-slate-200/90 p-6 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-emerald-600" />
                  AI Model Processing Telemetry (MongoDB processing_logs)
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Chronological execution trace across PaddleOCR and classifier models
                </p>
              </div>
            </div>

            <div className="space-y-3 pt-2">
              {logs.map((log) => (
                <div
                  key={log.log_id}
                  className="p-3.5 rounded-lg border border-slate-100 bg-slate-50 flex items-start justify-between text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">
                        {log.metadata?.model_name || `Model #${log.model_id}`}
                      </span>
                      <StatusBadge status={log.status} size="sm" />
                    </div>
                    {log.error_message ? (
                      <p className="text-[11px] text-rose-600 font-mono">{log.error_message}</p>
                    ) : (
                      <p className="text-[11px] text-slate-500">
                        Duration: {log.processing_time.toFixed(1)} ms
                      </p>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono whitespace-nowrap">
                    {formatDateTime(log.created_at)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Document Preview Modal */}
      <DocumentPreviewModal
        document={document}
        ocrText={extractions?.raw_ocr_text}
        extractedJson={extractions?.structured_json}
        isOpen={previewOpen}
        onClose={() => setPreviewOpen(false)}
      />
    </div>
  );
};
