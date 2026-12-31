import React, { useState } from 'react';
import { X, FileText, Code2, Eye, Download, Copy, Check } from 'lucide-react';
import { DocumentItem } from '@/types';
import { formatTypeName, formatDate, formatConfidence } from '@/utils/formatters';

interface DocumentPreviewModalProps {
  document: DocumentItem | null;
  ocrText?: string | null;
  extractedJson?: Record<string, any> | null;
  isOpen: boolean;
  onClose: () => void;
}

export const DocumentPreviewModal: React.FC<DocumentPreviewModalProps> = ({
  document,
  ocrText,
  extractedJson,
  isOpen,
  onClose,
}) => {
  const [activeTab, setActiveTab] = useState<'preview' | 'ocr' | 'json'>('preview');
  const [copied, setCopied] = useState(false);

  if (!isOpen || !document) return null;

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center text-primary-700">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">{document.file_name}</h3>
              <p className="text-xs text-slate-500">
                {formatTypeName(document.type_name)} • Uploaded {formatDate(document.upload_date)} • Confidence: {formatConfidence(document.confidence_score)}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab navigation */}
        <div className="px-6 border-b border-slate-200 flex gap-6 bg-white text-sm">
          <button
            onClick={() => setActiveTab('preview')}
            className={`py-3 font-medium flex items-center gap-2 border-b-2 transition-colors ${
              activeTab === 'preview'
                ? 'border-primary-600 text-primary-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Eye className="w-4 h-4" />
            Document View
          </button>
          <button
            onClick={() => setActiveTab('ocr')}
            className={`py-3 font-medium flex items-center gap-2 border-b-2 transition-colors ${
              activeTab === 'ocr'
                ? 'border-primary-600 text-primary-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <FileText className="w-4 h-4" />
            Transcribed OCR Text
          </button>
          <button
            onClick={() => setActiveTab('json')}
            className={`py-3 font-medium flex items-center gap-2 border-b-2 transition-colors ${
              activeTab === 'json'
                ? 'border-primary-600 text-primary-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Code2 className="w-4 h-4" />
            Extracted JSON Tree
          </button>
        </div>

        {/* Content body */}
        <div className="p-6 overflow-y-auto flex-1 bg-slate-50">
          {activeTab === 'preview' && (
            <div className="bg-white rounded-xl border border-slate-200 p-8 shadow-sm max-w-2xl mx-auto min-h-[400px] flex flex-col justify-between">
              <div>
                <div className="flex justify-between items-start border-b border-slate-200 pb-6 mb-6">
                  <div>
                    <span className="text-xs uppercase tracking-wider text-primary-700 font-bold bg-primary-50 px-2 py-1 rounded">
                      {formatTypeName(document.type_name)}
                    </span>
                    <h2 className="text-xl font-bold text-slate-900 mt-2">{document.business_name || 'MSME Enterprise'}</h2>
                    <p className="text-xs text-slate-500 mt-0.5">Original File: {document.file_name}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-xs font-semibold text-slate-400">DOCUMENT ID</p>
                    <p className="text-lg font-mono font-bold text-slate-800">#{document.document_id.toString().padStart(6, '0')}</p>
                    <p className="text-xs text-slate-500 mt-1">{formatDate(document.upload_date)}</p>
                  </div>
                </div>

                {/* Simulated / rendered invoice body */}
                <div className="space-y-4 text-xs text-slate-600 leading-relaxed font-mono bg-slate-50/70 p-4 rounded-lg border border-slate-100">
                  <p className="text-slate-800 font-bold">=== TRANSCRIBED CONTENT PREVIEW ===</p>
                  <p className="whitespace-pre-wrap">
                    {ocrText || "Document scanned with PaddleOCR.\nDocument classified as " + formatTypeName(document.type_name) + ".\nAll relevant key fields extracted and normalized into PostgreSQL."}
                  </p>
                </div>
              </div>

              <div className="pt-6 border-t border-slate-200 flex justify-between items-center text-xs text-slate-400">
                <span>Verified by DocuMind AI Engine</span>
                <span>Format: {document.file_type.toUpperCase()}</span>
              </div>
            </div>
          )}

          {activeTab === 'ocr' && (
            <div className="bg-navy-900 text-slate-200 rounded-xl p-5 font-mono text-xs overflow-x-auto relative">
              <button
                onClick={() => handleCopy(ocrText || '')}
                className="absolute top-4 right-4 bg-navy-800 hover:bg-navy-700 text-slate-300 px-3 py-1.5 rounded-lg text-xs font-sans flex items-center gap-1.5 transition-colors border border-slate-700"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy Text'}
              </button>
              <pre className="whitespace-pre-wrap leading-relaxed pr-24">
                {ocrText || "No raw OCR text recorded for this document version."}
              </pre>
            </div>
          )}

          {activeTab === 'json' && (
            <div className="bg-navy-900 text-slate-200 rounded-xl p-5 font-mono text-xs overflow-x-auto relative">
              <button
                onClick={() => handleCopy(JSON.stringify(extractedJson || {}, null, 2))}
                className="absolute top-4 right-4 bg-navy-800 hover:bg-navy-700 text-slate-300 px-3 py-1.5 rounded-lg text-xs font-sans flex items-center gap-1.5 transition-colors border border-slate-700"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy JSON'}
              </button>
              <pre className="whitespace-pre-wrap leading-relaxed pr-24 text-emerald-400">
                {extractedJson ? JSON.stringify(extractedJson, null, 2) : "{\n  \"message\": \"No unstructured JSON payload recorded for this version\"\n}"}
              </pre>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3 bg-white border-t border-slate-200 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
