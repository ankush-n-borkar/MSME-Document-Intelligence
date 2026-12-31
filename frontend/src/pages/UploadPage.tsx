import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ArrowRight,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { api } from '@/services/api';
import { AppUser, Business, DocumentUploadResult } from '@/types';
import { Notification, AlertType } from '@/components/common/Notification';
import { ConfidenceBadge } from '@/components/common/ConfidenceBadge';
import { StatusBadge } from '@/components/common/StatusBadge';
import { formatTypeName } from '@/utils/formatters';
import {
  ACTIVE_BUSINESS_EVENT,
  BUSINESSES_UPDATED_EVENT,
  getActiveBusinessId,
} from '@/utils/activeBusiness';

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [businessId, setBusinessId] = useState<number | null>(getActiveBusinessId() || null);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [users, setUsers] = useState<AppUser[]>([]);
  const [typeId, setTypeId] = useState<number>(0);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [processingStep, setProcessingStep] = useState<string>('');
  const [uploadedDocId, setUploadedDocId] = useState<number | null>(null);
  const [uploadResult, setUploadResult] = useState<DocumentUploadResult | null>(null);

  const [notification, setNotification] = useState<{
    type: AlertType;
    title: string;
    message?: string;
  } | null>(null);

  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    const loadBusinessesAndUsers = () => {
      Promise.all([api.getBusinesses(), api.getUsers()]).then(([businessRows, userRows]) => {
        if (!active) return;
        setBusinesses(businessRows);
        setUsers(userRows);
        const preferred = getActiveBusinessId();
        const selected = businessRows.some((business) => business.business_id === preferred)
          ? preferred
          : businessRows[0]?.business_id;
        if (selected !== undefined) setBusinessId(selected);
      }).catch((err) => {
        if (active) setNotification({ type: 'error', title: 'Business data unavailable', message: err instanceof Error ? err.message : 'Unable to load business accounts.' });
      });
    };

    loadBusinessesAndUsers();
    const onActiveBusinessChange = (event: Event) => {
      const nextId = (event as CustomEvent<number>).detail;
      if (nextId) setBusinessId(nextId);
    };
    const onBusinessesUpdated = () => loadBusinessesAndUsers();

    window.addEventListener(ACTIVE_BUSINESS_EVENT, onActiveBusinessChange);
    window.addEventListener(BUSINESSES_UPDATED_EVENT, onBusinessesUpdated);
    return () => {
      active = false;
      window.removeEventListener(ACTIVE_BUSINESS_EVENT, onActiveBusinessChange);
      window.removeEventListener(BUSINESSES_UPDATED_EVENT, onBusinessesUpdated);
    };
  }, []);

  const handleDragEnter = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      handleFileSelected(e.target.files[0]);
    }
  };

  const handleFileSelected = (file: File) => {
    setNotification(null);
    const validExtensions = ['pdf', 'jpg', 'jpeg', 'png', 'tiff'];
    const ext = file.name.split('.').pop()?.toLowerCase();

    if (!ext || !validExtensions.includes(ext)) {
      setNotification({
        type: 'error',
        title: 'Unsupported file type',
        message: `Please upload a PDF or image file (PDF, JPG, PNG, TIFF). Provided: .${ext}`,
      });
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setNotification({
        type: 'error',
        title: 'File size exceeds 10MB',
        message: `Your file size is ${(file.size / (1024 * 1024)).toFixed(2)}MB. Maximum allowed is 10MB.`,
      });
      return;
    }

    setSelectedFile(file);
  };

  const handleUploadSubmit = async () => {
    if (!selectedFile) return;
    const selectedUser = users.find((user) => user.business_id === businessId);
    if (businessId === null || !selectedUser) {
      setNotification({ type: 'error', title: 'No business user is available', message: 'Choose a business with a registered user before uploading.' });
      return;
    }

    setUploading(true);
    setUploadProgress(5);
    setProcessingStep('Uploading file and checking duplicates...');
    setUploadResult(null);
    setUploadedDocId(null);

    try {
      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('user_id', String(selectedUser.user_id));
      formData.append('business_id', String(businessId));
      formData.append('async_processing', 'true');
      if (typeId > 0) {
        formData.append('type_id', String(typeId));
      }

      const initialResponse = await api.uploadDocument(formData);
      let finalResponse: DocumentUploadResult = initialResponse;

      if (initialResponse.status === 'processing') {
        setUploadProgress(15);
        setProcessingStep(initialResponse.message || 'Queued for OCR processing...');

        const maxWaitMs = 5 * 60 * 1000;
        const startedAt = Date.now();
        while (isMountedRef.current) {
          if (Date.now() - startedAt > maxWaitMs) {
            throw new Error('Document processing exceeded the 5-minute polling limit.');
          }
          await new Promise((resolve) => window.setTimeout(resolve, 750));
          if (!isMountedRef.current) return;

          const statusRes = await api.getDocumentProcessingStatus(initialResponse.document_id);
          setUploadProgress(statusRes.progress);
          setProcessingStep(statusRes.message);

          if (statusRes.stage === 'failed' || statusRes.status === 'failed') {
            if (statusRes.result) {
              finalResponse = statusRes.result;
              break;
            }
            throw new Error(statusRes.error || statusRes.message || 'Document processing failed.');
          }

          if (statusRes.status !== 'processing' && statusRes.stage === 'completed') {
            finalResponse = statusRes.result || {
              ...initialResponse,
              status: statusRes.status as DocumentUploadResult['status'],
              message: statusRes.message,
              stage_timings: statusRes.stage_timings || null,
            };
            break;
          }
        }
      }

      if (!isMountedRef.current) return;

      setUploadProgress(finalResponse.status === 'failed' ? 0 : 100);
      setProcessingStep(
        finalResponse.status === 'failed'
          ? finalResponse.message
          : 'Completed! Results persisted to PostgreSQL and MongoDB.',
      );
      setUploadedDocId(finalResponse.document_id);
      setUploadResult(finalResponse);

      setNotification({
        type: finalResponse.partial_failure_warning || finalResponse.status === 'failed' ? 'warning' : 'success',
        title:
          finalResponse.status === 'failed'
            ? 'Document Uploaded, OCR Failed'
            : 'Document Uploaded & Processed',
        message: finalResponse.message,
      });
    } catch (err: any) {
      if (!isMountedRef.current) return;
      setUploadProgress(0);
      setProcessingStep('');
      setNotification({
        type: 'error',
        title: 'Upload Processing Failed',
        message: err.message || 'An error occurred while uploading the document.',
      });
    } finally {
      if (isMountedRef.current) {
        setUploading(false);
      }
    }
  };

  const handleReset = () => {
    setSelectedFile(null);
    setUploadedDocId(null);
    setUploadResult(null);
    setUploadProgress(0);
    setProcessingStep('');
    setNotification(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Upload Business Document</h1>
        <p className="text-sm text-slate-500 mt-1">
          Upload an invoice, purchase order, quotation, delivery challan or receipt for automated OCR extraction.
        </p>
      </div>

      {notification && (
        <Notification
          type={notification.type}
          title={notification.title}
          message={notification.message}
          onClose={() => setNotification(null)}
        />
      )}

      {/* Upload Box */}
      <div className="bg-white rounded-2xl border border-slate-200/90 shadow-sm p-8 space-y-6">
        {/* Drag and Drop Zone */}
        <div
          onDragEnter={handleDragEnter}
          onDragOver={handleDragEnter}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-all ${
            dragOver
              ? 'border-primary-500 bg-primary-50/50 scale-[0.99]'
              : selectedFile
              ? 'border-emerald-300 bg-emerald-50/30'
              : 'border-slate-300 hover:border-primary-400 hover:bg-slate-50/60'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            accept=".pdf,.jpg,.jpeg,.png,.tiff"
            onChange={handleFileInputChange}
          />

          <div className="flex flex-col items-center justify-center gap-3">
            <div
              className={`w-14 h-14 rounded-2xl flex items-center justify-center transition-colors ${
                selectedFile ? 'bg-emerald-100 text-emerald-600' : 'bg-primary-100 text-primary-600'
              }`}
            >
              {selectedFile ? <FileText className="w-7 h-7" /> : <UploadCloud className="w-7 h-7" />}
            </div>

            {selectedFile ? (
              <div>
                <p className="text-sm font-bold text-slate-900">{selectedFile.name}</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • Ready for processing
                </p>
                <span className="inline-block mt-3 text-xs text-primary-600 font-semibold underline">
                  Click to choose a different file
                </span>
              </div>
            ) : (
              <div>
                <p className="text-sm font-semibold text-slate-800">
                  Drag and drop your document here, or <span className="text-primary-600 underline">browse</span>
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  Supported formats: PDF, JPG, PNG, TIFF (Max file size: 10 MB)
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Target Metadata Configuration */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              Target MSME Business
            </label>
            <select
              value={businessId || ''}
              onChange={(e) => setBusinessId(Number(e.target.value))}
              disabled={uploading}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg py-2 px-3 text-sm text-slate-900 focus:outline-none focus:border-primary-500"
            >
              {businesses.length === 0 && <option value="">No businesses available</option>}
              {businesses.map((business) => (
                <option key={business.business_id} value={business.business_id}>{business.business_name}</option>
              ))}
            </select>
            <p className="text-[11px] text-slate-400 mt-1">
              Scopes invoice numbers and vendor master to this enterprise.
            </p>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              Declared Document Type
            </label>
            <select
              value={typeId}
              onChange={(e) => setTypeId(Number(e.target.value))}
              disabled={uploading}
              className="w-full bg-slate-50 border border-slate-200 rounded-lg py-2 px-3 text-sm text-slate-900 focus:outline-none focus:border-primary-500"
            >
              <option value={0}>Auto-detect (AI Document Classifier)</option>
              <option value={1}>Tax Invoice</option>
              <option value={2}>Purchase Order</option>
              <option value={3}>Delivery Challan</option>
              <option value={4}>Price Quotation</option>
              <option value={5}>Payment Receipt</option>
            </select>
            <p className="text-[11px] text-slate-400 mt-1">
              AI classifier will automatically detect or verify the document category during OCR.
            </p>
          </div>
        </div>

        {/* Pipeline Summary Card after Upload */}
        {uploadResult && (
          <div className="bg-slate-50 rounded-xl p-5 border border-slate-200 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold text-slate-700">Classification:</span>
                <span className="text-xs font-bold uppercase tracking-wider text-primary-700 bg-primary-50 px-2 py-0.5 rounded">
                  {formatTypeName(uploadResult.type_name || 'unclassified')}
                </span>
                {uploadResult.status && <StatusBadge status={uploadResult.status} size="sm" />}
              </div>
              <div className="flex items-center gap-3 text-xs text-slate-600">
                {typeof uploadResult.ocr_word_count === 'number' && (
                  <span>OCR Words: <strong>{uploadResult.ocr_word_count}</strong></span>
                )}
                <ConfidenceBadge score={uploadResult.confidence_score ?? null} showBar={true} />
              </div>
            </div>

            {uploadResult.validation_warnings && uploadResult.validation_warnings.length > 0 && (
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 space-y-1.5">
                <p className="text-xs font-bold text-amber-800 flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4" />
                  Validation & Review Warnings ({uploadResult.validation_warnings.length})
                </p>
                <ul className="list-disc list-inside text-xs text-amber-700 space-y-0.5">
                  {uploadResult.validation_warnings.map((w, idx) => (
                    <li key={idx}>{w.message}</li>
                  ))}
                </ul>
              </div>
            )}

            {uploadResult.partial_failure_warning && (
              <div className="bg-rose-50 border border-rose-200 rounded-lg p-3 text-xs text-rose-700">
                <strong>Dual-Database Notice:</strong> {uploadResult.partial_failure_warning}
              </div>
            )}
          </div>
        )}

        {/* Progress Tracker */}
        {uploading && (
          <div className="bg-slate-50 rounded-xl p-5 border border-slate-200 space-y-3">
            <div className="flex justify-between items-center text-xs">
              <span className="font-semibold text-slate-700 flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-primary-600" />
                {processingStep}
              </span>
              <span className="font-mono font-bold text-primary-600">{uploadProgress}%</span>
            </div>
            <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-primary-600 transition-all duration-300 rounded-full"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {/* Actions Bar */}
        <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
          <button
            type="button"
            onClick={handleReset}
            disabled={uploading}
            className="px-4 py-2 border border-slate-200 hover:bg-slate-50 text-slate-600 text-sm font-semibold rounded-lg transition-colors"
          >
            Clear Selection
          </button>

          <div className="flex items-center gap-3">
            {uploadedDocId && (
              <button
                type="button"
                onClick={() => navigate(`/documents/${uploadedDocId}`)}
                className="inline-flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold rounded-lg shadow-sm transition-colors"
              >
                View Document Details
                <ArrowRight className="w-4 h-4" />
              </button>
            )}

            <button
              type="button"
              onClick={handleUploadSubmit}
              disabled={!selectedFile || uploading}
              className={`inline-flex items-center gap-2 px-6 py-2 text-sm font-semibold rounded-lg shadow-sm transition-all ${
                !selectedFile || uploading
                  ? 'bg-slate-200 text-slate-400 cursor-not-allowed'
                  : 'bg-primary-600 hover:bg-primary-700 text-white shadow-primary-500/20'
              }`}
            >
              {uploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Processing Document...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Upload & Extract Fields
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
