import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  CheckSquare,
  Save,
  CheckCircle,
  XCircle,
  Plus,
  Trash2,
  FileText,
  AlertCircle,
  Sparkles,
  RefreshCw,
} from 'lucide-react';
import { api } from '@/services/api';
import { DocumentItem, ExtractedFieldItem, ValidationWarning } from '@/types';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { Notification, AlertType } from '@/components/common/Notification';
import { ConfidenceBadge } from '@/components/common/ConfidenceBadge';
import { formatTypeName, formatDate } from '@/utils/formatters';

export const ReviewPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const paramDocId = searchParams.get('document_id');

  const [pendingDocs, setPendingDocs] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<number | null>(paramDocId ? Number(paramDocId) : null);
  const [currentDoc, setCurrentDoc] = useState<DocumentItem | null>(null);

  const [fields, setFields] = useState<ExtractedFieldItem[]>([]);
  const [ocrText, setOcrText] = useState<string>('');
  const [validationWarnings, setValidationWarnings] = useState<ValidationWarning[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [newFieldName, setNewFieldName] = useState('');
  const [newFieldValue, setNewFieldValue] = useState('');

  const [notification, setNotification] = useState<{
    type: AlertType;
    title: string;
    message?: string;
  } | null>(null);

  // Load all documents for the dropdown / queue
  useEffect(() => {
    async function initQueue() {
      try {
        const allDocs = await api.getDocuments();
        setPendingDocs(allDocs);
        if (!selectedDocId && allDocs.length > 0) {
          // Default to first document or one marked pending
          const pending = allDocs.find((d) => d.status === 'pending') || allDocs[0];
          setSelectedDocId(pending.document_id);
        }
      } catch (err) {
        console.error('Failed to load review queue:', err);
      } finally {
        setLoading(false);
      }
    }
    initQueue();
  }, []);

  // When selectedDocId changes, load its extractions & metadata
  useEffect(() => {
    if (!selectedDocId) return;

    async function loadDocDetails() {
      setLoading(true);
      setNotification(null);
      try {
        const [docData, extData] = await Promise.all([
          api.getDocument(selectedDocId!),
          api.getDocumentExtractions(selectedDocId!),
        ]);
        setCurrentDoc(docData);
        setFields(extData.fields);
        setOcrText(extData.raw_ocr_text || 'No raw OCR transcription found for this document.');
        setValidationWarnings(extData.validation_warnings || []);
      } catch (err: any) {
        setNotification({
          type: 'error',
          title: 'Failed to load document fields',
          message: err.message,
        });
      } finally {
        setLoading(false);
      }
    }
    loadDocDetails();
  }, [selectedDocId]);

  const handleFieldChange = (index: number, val: string) => {
    const updated = [...fields];
    updated[index].field_value = val;
    updated[index].confidence_score = 1.0; // user-edited fields have 100% confidence
    setFields(updated);
  };

  const handleAddField = () => {
    if (!newFieldName.trim()) return;
    setFields([
      ...fields,
      {
        field_name: newFieldName.trim().toLowerCase().replace(/\s+/g, '_'),
        field_value: newFieldValue.trim(),
        confidence_score: 1.0,
      },
    ]);
    setNewFieldName('');
    setNewFieldValue('');
  };

  const handleDeleteField = (index: number) => {
    setFields(fields.filter((_, i) => i !== index));
  };

  const handleSaveCorrections = async () => {
    if (!selectedDocId) return;
    setSaving(true);
    try {
      const payload = fields.map((f) => ({
        field_name: f.field_name,
        field_value: f.field_value || '',
        confidence_score: f.confidence_score || 1.0,
      }));

      const saved = await api.updateDocumentExtractions(
        selectedDocId,
        payload,
        true, // Creates a new version in MongoDB
        'Human correction performed via Web Review Dashboard'
      );
      setValidationWarnings(saved.validation_warnings || []);

      setNotification({
        type: 'success',
        title: 'Corrections Saved Successfully',
        message: 'Updated PostgreSQL extracted_data and recorded a new MongoDB version snapshot.',
      });
    } catch (err: any) {
      setNotification({
        type: 'error',
        title: 'Failed to save changes',
        message: err.message,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleApprove = async () => {
    if (!selectedDocId) return;
    try {
      await api.approveDocument(selectedDocId, 'Approved during review process');
      setNotification({
        type: 'success',
        title: 'Document Approved',
        message: 'Document status marked as Completed in PostgreSQL.',
      });
      if (currentDoc) setCurrentDoc({ ...currentDoc, status: 'completed' });
    } catch (err: any) {
      setNotification({ type: 'error', title: 'Approval failed', message: err.message });
    }
  };

  const handleReject = async () => {
    if (!selectedDocId) return;
    const reason = prompt('Please enter a rejection reason:');
    if (!reason) return;
    try {
      await api.rejectDocument(selectedDocId, reason);
      setNotification({
        type: 'warning',
        title: 'Document Rejected',
        message: `Marked as failed / rejected. Reason: ${reason}`,
      });
      if (currentDoc) setCurrentDoc({ ...currentDoc, status: 'failed' });
    } catch (err: any) {
      setNotification({ type: 'error', title: 'Rejection failed', message: err.message });
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Title & Queue Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Review & Verify Extractions</h1>
          <p className="text-sm text-slate-500 mt-1">
            Human-in-the-loop review interface to inspect OCR transcriptions and correct relational fields.
          </p>
        </div>

        {/* Queue Dropdown */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-600 whitespace-nowrap">Select Document:</span>
          <select
            value={selectedDocId || ''}
            onChange={(e) => {
              const val = Number(e.target.value);
              setSelectedDocId(val);
              setSearchParams({ document_id: String(val) });
            }}
            className="bg-white border border-slate-300 text-slate-800 rounded-lg text-xs font-medium py-2 px-3 shadow-sm focus:outline-none focus:border-primary-500"
          >
            {pendingDocs.map((d) => (
              <option key={d.document_id} value={d.document_id}>
                #{d.document_id.toString().padStart(4, '0')} — {d.file_name} ({formatTypeName(d.type_name)})
              </option>
            ))}
          </select>
        </div>
      </div>

      {notification && (
        <Notification
          type={notification.type}
          title={notification.title}
          message={notification.message}
          onClose={() => setNotification(null)}
        />
      )}

      {loading ? (
        <LoadingSpinner message="Loading review data and OCR output..." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Left Column: Original OCR Transcription */}
          <div className="bg-white rounded-xl border border-slate-200/90 shadow-sm flex flex-col h-[700px] overflow-hidden">
            <div className="p-4 border-b border-slate-200 bg-slate-50/70 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-primary-600" />
                <h3 className="text-sm font-bold text-slate-900">Original OCR Transcription</h3>
              </div>
              <span className="text-[11px] font-mono text-slate-500">PaddleOCR Text Output</span>
            </div>
            <div className="p-5 flex-1 bg-navy-950 text-slate-200 font-mono text-xs overflow-y-auto leading-relaxed select-text">
              <pre className="whitespace-pre-wrap">{ocrText}</pre>
            </div>
            <div className="p-3 border-t border-slate-200 bg-slate-50 text-[11px] text-slate-500 flex justify-between">
              <span>Source: MongoDB document_versions</span>
              <span>Document #{currentDoc?.document_id}</span>
            </div>
          </div>

          {/* Right Column: Editable Extracted Fields */}
          <div className="bg-white rounded-xl border border-slate-200/90 shadow-sm flex flex-col h-[700px] overflow-hidden">
            <div className="p-4 border-b border-slate-200 bg-slate-50/70 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-primary-600" />
                <h3 className="text-sm font-bold text-slate-900">Structured Fields (PostgreSQL)</h3>
              </div>
              <span className="text-[11px] font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded">
                Live Edit Mode
              </span>
            </div>

            {/* Field Editing List */}
            <div className="p-6 flex-1 overflow-y-auto space-y-4">
              {validationWarnings.length > 0 && (
                <div className="p-3.5 rounded-lg border border-amber-200 bg-amber-50 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
                    <AlertCircle className="w-4 h-4 text-amber-600" />
                    Validation Warnings ({validationWarnings.length})
                  </div>
                  <ul className="list-disc list-inside text-[11px] text-amber-800 space-y-0.5">
                    {validationWarnings.map((w, i) => (
                      <li key={i}>
                        {w.field_name ? <strong className="font-mono">{w.field_name}: </strong> : null}
                        {w.message}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {fields.map((field, idx) => (
                <div key={idx} className="p-3 rounded-lg border border-slate-200 bg-slate-50/50 space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-mono font-bold text-slate-700">
                      {field.field_name}
                    </label>
                    <div className="flex items-center gap-2">
                      <ConfidenceBadge score={field.confidence_score} />
                      <button
                        onClick={() => handleDeleteField(idx)}
                        className="text-slate-400 hover:text-rose-600 p-0.5 transition-colors"
                        title="Delete Field"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <input
                    type="text"
                    value={field.field_value || ''}
                    onChange={(e) => handleFieldChange(idx, e.target.value)}
                    className="w-full bg-white border border-slate-300 rounded-md py-1.5 px-3 text-xs font-medium text-slate-900 focus:outline-none focus:border-primary-500 focus:ring-1 focus:ring-primary-500"
                  />
                </div>
              ))}

              {/* Add New Field Box */}
              <div className="pt-2 border-t border-dashed border-slate-200 space-y-2">
                <span className="text-xs font-bold text-slate-700 flex items-center gap-1">
                  <Plus className="w-3.5 h-3.5 text-primary-600" /> Add Custom Field
                </span>
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder="field_name (e.g. gstin)"
                    value={newFieldName}
                    onChange={(e) => setNewFieldName(e.target.value)}
                    className="flex-1 bg-slate-50 border border-slate-300 rounded-md py-1 px-2.5 text-xs focus:outline-none focus:border-primary-500"
                  />
                  <input
                    type="text"
                    placeholder="Extracted Value"
                    value={newFieldValue}
                    onChange={(e) => setNewFieldValue(e.target.value)}
                    className="flex-1 bg-slate-50 border border-slate-300 rounded-md py-1 px-2.5 text-xs focus:outline-none focus:border-primary-500"
                  />
                  <button
                    onClick={handleAddField}
                    className="px-3 py-1 bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold rounded-md transition-colors"
                  >
                    Add
                  </button>
                </div>
              </div>
            </div>

            {/* Bottom Actions Bar */}
            <div className="p-4 border-t border-slate-200 bg-slate-50/70 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <button
                  onClick={handleApprove}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
                >
                  <CheckCircle className="w-4 h-4" />
                  Approve
                </button>
                <button
                  onClick={handleReject}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 border border-rose-300 text-rose-600 hover:bg-rose-50 text-xs font-semibold rounded-lg transition-colors"
                >
                  <XCircle className="w-4 h-4" />
                  Reject
                </button>
              </div>

              <button
                onClick={handleSaveCorrections}
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-5 py-2 bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold rounded-lg shadow-sm shadow-primary-500/20 transition-all disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                {saving ? 'Saving...' : 'Save Corrections (New Snapshot)'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
