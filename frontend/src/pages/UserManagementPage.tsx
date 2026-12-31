import React, { useCallback, useEffect, useState } from 'react';
import {
  Users,
  UserPlus,
  Edit3,
  Shield,
  CheckCircle2,
  XCircle,
  X,
  Loader2,
  Search,
} from 'lucide-react';
import { api } from '@/services/api';
import { AppUser, Business, UserRole } from '@/types';
import { useAuth } from '@/contexts/AuthContext';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { Notification, AlertType } from '@/components/common/Notification';
import { formatDate } from '@/utils/formatters';

const ROLE_LABELS: Record<UserRole, { label: string; badge: string; summary: string }> = {
  admin: {
    label: 'Administrator',
    badge: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    summary: 'Full platform access, user & role administration, enterprise setup, and all document actions.',
  },
  manager: {
    label: 'Manager',
    badge: 'bg-primary-50 text-primary-700 border-primary-200',
    summary: 'Enterprise directory, document lifecycle (archive/delete), review approvals, and analytics.',
  },
  reviewer: {
    label: 'Reviewer',
    badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    summary: 'Document inspection, OCR reprocessing, field correction, approvals, and analytics.',
  },
  staff: {
    label: 'Staff',
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    summary: 'Document upload and viewing permitted business documents.',
  },
};

export const UserManagementPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<AppUser[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [notification, setNotification] = useState<{ type: AlertType; title: string; message?: string } | null>(null);

  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingUser, setEditingUser] = useState<AppUser | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [formName, setFormName] = useState('');
  const [formEmail, setFormEmail] = useState('');
  const [formPassword, setFormPassword] = useState('');
  const [formRole, setFormRole] = useState<UserRole>('staff');
  const [formBusinessId, setFormBusinessId] = useState<number>(1);
  const [formPhone, setFormPhone] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [uRows, bRows] = await Promise.all([api.getUsers(), api.getBusinesses()]);
      setUsers(uRows);
      setBusinesses(bRows);
      if (bRows.length > 0 && !bRows.some((b) => b.business_id === formBusinessId)) {
        setFormBusinessId(bRows[0].business_id);
      }
    } catch (err) {
      setNotification({
        type: 'error',
        title: 'Failed to load user directory',
        message: err instanceof Error ? err.message : 'Unable to fetch users.',
      });
    } finally {
      setLoading(false);
    }
  }, [formBusinessId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreateModal = () => {
    setEditingUser(null);
    setFormName('');
    setFormEmail('');
    setFormPassword('');
    setFormRole('staff');
    setFormBusinessId(businesses[0]?.business_id || 1);
    setFormPhone('');
    setModalMode('create');
  };

  const openEditModal = (u: AppUser) => {
    setEditingUser(u);
    setFormName(u.name);
    setFormEmail(u.email);
    setFormPassword('');
    setFormRole(u.role);
    setFormBusinessId(u.business_id);
    setFormPhone(u.phone || '');
    setModalMode('edit');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setNotification(null);
    try {
      if (modalMode === 'create') {
        const created = await api.createUser({
          name: formName.trim(),
          email: formEmail.trim(),
          password: formPassword,
          role: formRole,
          business_id: formBusinessId,
          phone: formPhone.trim() || undefined,
        });
        setUsers((prev) => [...prev, created]);
        setNotification({
          type: 'success',
          title: 'User Account Created',
          message: `${created.name} (${ROLE_LABELS[created.role].label}) can now sign in.`,
        });
      } else if (modalMode === 'edit' && editingUser) {
        const updated = await api.updateUser(editingUser.user_id, {
          name: formName.trim(),
          email: formEmail.trim(),
          role: formRole,
          business_id: formBusinessId,
          phone: formPhone.trim() || undefined,
        });
        setUsers((prev) => prev.map((u) => (u.user_id === updated.user_id ? updated : u)));
        setNotification({
          type: 'success',
          title: 'User Account Updated',
          message: `Saved changes for ${updated.name}.`,
        });
      }
      setModalMode(null);
    } catch (err) {
      setNotification({
        type: 'error',
        title: modalMode === 'create' ? 'User Creation Failed' : 'User Update Failed',
        message: err instanceof Error ? err.message : 'Unable to save user.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleActive = async (u: AppUser) => {
    const nextActive = !(u.is_active ?? true);
    try {
      const updated = await api.updateUser(u.user_id, { is_active: nextActive });
      setUsers((prev) => prev.map((row) => (row.user_id === updated.user_id ? updated : row)));
      setNotification({
        type: 'success',
        title: nextActive ? 'Account Activated' : 'Account Deactivated',
        message: `${updated.name} is now ${nextActive ? 'active' : 'deactivated'}.`,
      });
    } catch (err) {
      setNotification({
        type: 'error',
        title: 'Status Update Failed',
        message: err instanceof Error ? err.message : 'Unable to update account status.',
      });
    }
  };

  const filteredUsers = users.filter((u) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      u.name.toLowerCase().includes(q) ||
      u.email.toLowerCase().includes(q) ||
      (u.business_name || '').toLowerCase().includes(q) ||
      u.role.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">User &amp; Role Administration</h1>
          <p className="text-sm text-slate-500 mt-1">
            Manage team accounts, enterprise assignments, active status, and role-based permissions.
          </p>
        </div>
        <button
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white text-sm font-semibold rounded-lg shadow-sm transition-colors"
        >
          <UserPlus className="w-4 h-4" />
          Add User
        </button>
      </div>

      {notification && (
        <Notification
          type={notification.type}
          title={notification.title}
          message={notification.message}
          onClose={() => setNotification(null)}
        />
      )}

      {/* Role Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {(Object.keys(ROLE_LABELS) as UserRole[]).map((roleKey) => {
          const info = ROLE_LABELS[roleKey];
          const count = users.filter((u) => u.role === roleKey).length;
          return (
            <div key={roleKey} className="bg-white rounded-xl border border-slate-200/90 p-4 shadow-sm space-y-2">
              <div className="flex items-center justify-between">
                <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${info.badge}`}>
                  {info.label}
                </span>
                <span className="text-xs font-mono font-semibold text-slate-500">{count} user(s)</span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">{info.summary}</p>
            </div>
          );
        })}
      </div>

      {/* User Directory Table */}
      <div className="bg-white rounded-xl border border-slate-200/90 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center justify-between gap-4">
          <div className="relative max-w-sm flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search users by name, email, role, or enterprise..."
              className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-900 focus:outline-none focus:border-primary-500"
            />
          </div>
          <span className="text-xs text-slate-500 font-medium">{filteredUsers.length} accounts</span>
        </div>

        {loading ? (
          <LoadingSpinner message="Loading user accounts..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="py-3 px-6">User</th>
                  <th className="py-3 px-6">Role</th>
                  <th className="py-3 px-6">Enterprise</th>
                  <th className="py-3 px-6">Status</th>
                  <th className="py-3 px-6">Last Login</th>
                  <th className="py-3 px-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {filteredUsers.map((u) => {
                  const roleInfo = ROLE_LABELS[u.role] || ROLE_LABELS.staff;
                  const active = u.is_active ?? true;
                  const isSelf = currentUser?.user_id === u.user_id;
                  return (
                    <tr key={u.user_id} className="hover:bg-slate-50/70">
                      <td className="py-3.5 px-6">
                        <div className="font-semibold text-slate-900 flex items-center gap-2">
                          <Users className="w-3.5 h-3.5 text-slate-400" />
                          {u.name}
                          {isSelf && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-medium">
                              You
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-500 mt-0.5">{u.email}</div>
                      </td>
                      <td className="py-3.5 px-6">
                        <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${roleInfo.badge}`}>
                          {roleInfo.label}
                        </span>
                      </td>
                      <td className="py-3.5 px-6 text-slate-600">{u.business_name || `Business #${u.business_id}`}</td>
                      <td className="py-3.5 px-6">
                        {active ? (
                          <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-rose-700 font-semibold">
                            <XCircle className="w-3.5 h-3.5" /> Deactivated
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 px-6 text-slate-500">
                        {u.last_login_at ? formatDate(u.last_login_at) : 'Never signed in'}
                      </td>
                      <td className="py-3.5 px-6 text-right space-x-2 whitespace-nowrap">
                        <button
                          onClick={() => openEditModal(u)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 font-medium"
                        >
                          <Edit3 className="w-3 h-3" /> Edit
                        </button>
                        {!isSelf && (
                          <button
                            onClick={() => handleToggleActive(u)}
                            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded border font-medium ${
                              active
                                ? 'border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100'
                                : 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                            }`}
                          >
                            <Shield className="w-3 h-3" />
                            {active ? 'Deactivate' : 'Activate'}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create / Edit Modal */}
      {modalMode && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-lg overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {modalMode === 'create' ? 'Add Team Member' : `Edit User: ${editingUser?.name}`}
              </h3>
              <button onClick={() => setModalMode(null)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleSubmit} className="p-6 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-900 focus:outline-none focus:border-primary-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address *</label>
                <input
                  type="email"
                  required
                  value={formEmail}
                  onChange={(e) => setFormEmail(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-900 focus:outline-none focus:border-primary-500"
                />
              </div>

              {modalMode === 'create' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Initial Password * (min 8 chars)
                  </label>
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={formPassword}
                    onChange={(e) => setFormPassword(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-900 focus:outline-none focus:border-primary-500"
                  />
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Role *</label>
                  <select
                    value={formRole}
                    onChange={(e) => setFormRole(e.target.value as UserRole)}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-900 focus:outline-none focus:border-primary-500"
                  >
                    <option value="admin">Administrator</option>
                    <option value="manager">Manager</option>
                    <option value="reviewer">Reviewer</option>
                    <option value="staff">Staff</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Assigned Enterprise *</label>
                  <select
                    value={formBusinessId}
                    onChange={(e) => setFormBusinessId(Number(e.target.value))}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-900 focus:outline-none focus:border-primary-500"
                  >
                    {businesses.map((b) => (
                      <option key={b.business_id} value={b.business_id}>
                        {b.business_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Phone Number</label>
                <input
                  type="tel"
                  value={formPhone}
                  onChange={(e) => setFormPhone(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm text-slate-900 focus:outline-none focus:border-primary-500"
                />
              </div>

              <div className="pt-2 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setModalMode(null)}
                  className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 rounded-lg bg-primary-600 hover:bg-primary-700 disabled:opacity-60 text-white text-xs font-semibold inline-flex items-center gap-2"
                >
                  {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  {modalMode === 'create' ? 'Create User' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
