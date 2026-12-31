import React, { useState } from 'react';
import { Building2, Loader2, X } from 'lucide-react';
import { api } from '@/services/api';
import { Business, BusinessCreatePayload } from '@/types';

interface AddBusinessModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (created: Business) => void;
}

const INITIAL_FORM: BusinessCreatePayload = {
  business_name: '',
  industry_type: '',
  gstin: '',
  address: '',
  city: '',
  state: '',
  pin_code: '',
  phone: '',
  email: '',
};

const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;
const PIN_REGEX = /^[1-9][0-9]{5}$/;
const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export const AddBusinessModal: React.FC<AddBusinessModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [form, setForm] = useState<BusinessCreatePayload>(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<keyof BusinessCreatePayload, string>>>({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (!isOpen) return null;

  const updateField = (key: keyof BusinessCreatePayload, value: string) => {
    setForm((prev) => ({
      ...prev,
      [key]: key === 'gstin' ? value.toUpperCase() : value,
    }));
    if (fieldErrors[key]) {
      setFieldErrors((prev) => ({ ...prev, [key]: undefined }));
    }
    if (submitError) setSubmitError('');
  };

  const validate = (): boolean => {
    const errors: Partial<Record<keyof BusinessCreatePayload, string>> = {};
    if (!form.business_name.trim()) errors.business_name = 'Business name is required.';
    if (!form.industry_type.trim()) errors.industry_type = 'Business category / industry is required.';

    const gstin = (form.gstin || '').trim().toUpperCase();
    if (gstin && !GSTIN_REGEX.test(gstin)) {
      errors.gstin = 'Enter a valid 15-character Indian GSTIN (e.g. 27AABCU9603R1ZM).';
    }

    if (!form.city.trim()) errors.city = 'City is required.';
    if (!form.state.trim()) errors.state = 'State is required.';

    if (!form.pin_code.trim()) {
      errors.pin_code = 'PIN Code is required.';
    } else if (!PIN_REGEX.test(form.pin_code.trim())) {
      errors.pin_code = 'Enter a valid 6-digit Indian PIN code.';
    }

    const phone = (form.phone || '').trim();
    if (phone) {
      const digits = phone.replace(/\D/g, '');
      if (digits.length < 10 || digits.length > 15) {
        errors.phone = 'Contact number must contain 10 to 15 digits.';
      }
    }

    const email = (form.email || '').trim();
    if (email && !EMAIL_REGEX.test(email)) {
      errors.email = 'Enter a valid email address.';
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleClose = () => {
    if (submitting) return;
    setForm(INITIAL_FORM);
    setFieldErrors({});
    setSubmitError('');
    onClose();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    setSubmitting(true);
    setSubmitError('');
    try {
      const created = await api.createBusiness({
        business_name: form.business_name.trim(),
        industry_type: form.industry_type.trim(),
        gstin: (form.gstin || '').trim().toUpperCase() || undefined,
        address: (form.address || '').trim() || undefined,
        city: form.city.trim(),
        state: form.state.trim(),
        pin_code: form.pin_code.trim(),
        phone: (form.phone || '').trim() || undefined,
        email: (form.email || '').trim().toLowerCase() || undefined,
      });
      setForm(INITIAL_FORM);
      setFieldErrors({});
      onSuccess(created);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Failed to register enterprise.');
    } finally {
      setSubmitting(false);
    }
  };

  const inputClass = (key: keyof BusinessCreatePayload) =>
    `w-full bg-slate-50 border rounded-lg py-2 px-3 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-primary-500/20 ${
      fieldErrors[key] ? 'border-rose-400 focus:border-rose-500' : 'border-slate-200 focus:border-primary-500'
    }`;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div
        className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl overflow-hidden"
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-business-title"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-primary-100 text-primary-700 flex items-center justify-center">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <h2 id="add-business-title" className="text-base font-bold text-slate-900">
                Register New Enterprise
              </h2>
              <p className="text-xs text-slate-500">
                Add an MSME business to PostgreSQL and enable document uploads for it.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleClose}
            disabled={submitting}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
            {submitError && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800" role="alert">
                {submitError}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Business / Enterprise Name <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  value={form.business_name}
                  onChange={(e) => updateField('business_name', e.target.value)}
                  placeholder="e.g. Apex Precision Engineering Pvt Ltd"
                  className={inputClass('business_name')}
                />
                {fieldErrors.business_name && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.business_name}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Business Category / Industry <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  list="msme-industry-options"
                  value={form.industry_type}
                  onChange={(e) => updateField('industry_type', e.target.value)}
                  placeholder="e.g. Manufacturing, Electronics"
                  className={inputClass('industry_type')}
                />
                <datalist id="msme-industry-options">
                  <option value="Electronics" />
                  <option value="Textiles" />
                  <option value="Automotive" />
                  <option value="Manufacturing" />
                  <option value="Logistics" />
                  <option value="Retail & Trading" />
                  <option value="IT Services" />
                </datalist>
                {fieldErrors.industry_type && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.industry_type}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  GSTIN
                </label>
                <input
                  type="text"
                  maxLength={15}
                  value={form.gstin || ''}
                  onChange={(e) => updateField('gstin', e.target.value)}
                  placeholder="Optional 15-char GSTIN (e.g. 27AABCU9603R1ZM)"
                  className={`${inputClass('gstin')} font-mono uppercase`}
                />
                {fieldErrors.gstin && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.gstin}</p>}
              </div>

              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Business Address
                </label>
                <input
                  type="text"
                  value={form.address || ''}
                  onChange={(e) => updateField('address', e.target.value)}
                  placeholder="Optional street, industrial area, building no."
                  className={inputClass('address')}
                />
                {fieldErrors.address && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.address}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  City <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  value={form.city}
                  onChange={(e) => updateField('city', e.target.value)}
                  placeholder="e.g. Bengaluru"
                  className={inputClass('city')}
                />
                {fieldErrors.city && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.city}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  State <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  value={form.state}
                  onChange={(e) => updateField('state', e.target.value)}
                  placeholder="e.g. Karnataka"
                  className={inputClass('state')}
                />
                {fieldErrors.state && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.state}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  PIN Code <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  maxLength={6}
                  value={form.pin_code}
                  onChange={(e) => updateField('pin_code', e.target.value)}
                  placeholder="e.g. 560058"
                  className={`${inputClass('pin_code')} font-mono`}
                />
                {fieldErrors.pin_code && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.pin_code}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Contact Number
                </label>
                <input
                  type="tel"
                  value={form.phone || ''}
                  onChange={(e) => updateField('phone', e.target.value)}
                  placeholder="Optional (e.g. +91-80-23456789)"
                  className={inputClass('phone')}
                />
                {fieldErrors.phone && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.phone}</p>}
              </div>

              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Email Address
                </label>
                <input
                  type="email"
                  value={form.email || ''}
                  onChange={(e) => updateField('email', e.target.value)}
                  placeholder="Optional (e.g. admin@enterprise.com)"
                  className={inputClass('email')}
                />
                <p className="text-[11px] text-slate-400 mt-1">
                  Creates the primary enterprise administrator account for document uploads.
                </p>
                {fieldErrors.email && <p className="text-[11px] text-rose-600 mt-1">{fieldErrors.email}</p>}
              </div>
            </div>
          </div>

          {/* Footer */}
          <div className="px-6 py-4 bg-slate-50/70 border-t border-slate-200 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={handleClose}
              disabled={submitting}
              className="px-4 py-2 border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-lg transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-5 py-2 bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors disabled:opacity-60"
            >
              {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Save Business
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
