import React, { useEffect, useState } from 'react';
import {
  Building2,
  Users,
  Truck,
  Package,
  Search,
  Plus,
  Mail,
  Phone,
  MapPin,
  Tag,
  ShieldCheck,
} from 'lucide-react';
import { api } from '@/services/api';
import { AppUser, Business, Supplier, Product } from '@/types';
import { LoadingSpinner } from '@/components/common/LoadingSpinner';
import { Notification, AlertType } from '@/components/common/Notification';
import { AddBusinessModal } from '@/components/business/AddBusinessModal';
import { notifyBusinessesUpdated } from '@/utils/activeBusiness';

export const BusinessManagementPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'businesses' | 'users' | 'suppliers' | 'products'>('businesses');
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [users, setUsers] = useState<AppUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [error, setError] = useState('');
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [banner, setBanner] = useState<{ type: AlertType; title: string; message?: string } | null>(null);

  const loadMasterData = async () => {
    setLoading(true);
    try {
      const [bData, sData, pData, uData] = await Promise.all([
        api.getBusinesses(),
        api.getSuppliers(),
        api.getProducts(),
        api.getUsers(),
      ]);
      setBusinesses(bData);
      setSuppliers(sData);
      setProducts(pData);
      setUsers(uData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load master data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMasterData();
  }, []);

  const handleBusinessCreated = async (created: Business) => {
    setAddModalOpen(false);
    await loadMasterData();
    notifyBusinessesUpdated(created.business_id);
    setBanner({
      type: 'success',
      title: 'Enterprise Registered',
      message: `${created.business_name} (${created.gstin}) was saved to PostgreSQL and added to the Active Business selector.`,
    });
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Master Data & Business Directory</h1>
          <p className="text-sm text-slate-500 mt-1">
            Relational master entities stored in PostgreSQL: Enterprises, Authorized Users, Vendors, and Product Catalogs.
          </p>
        </div>
        {activeTab === 'businesses' && (
          <button
            type="button"
            onClick={() => setAddModalOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white text-sm font-semibold rounded-lg shadow-sm transition-colors self-start sm:self-auto"
          >
            <Plus className="w-4 h-4" />
            Add Business
          </button>
        )}
      </div>

      {banner && (
        <Notification
          type={banner.type}
          title={banner.title}
          message={banner.message}
          onClose={() => setBanner(null)}
        />
      )}
      {error && <Notification type="error" title="Master data could not be loaded" message={error} />}

      {/* Tabs Bar */}
      <div className="bg-white rounded-xl border border-slate-200/90 p-1 shadow-sm flex gap-1">
        <button
          onClick={() => { setActiveTab('businesses'); setSearchTerm(''); }}
          className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'businesses'
              ? 'bg-primary-600 text-white shadow-sm'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
          }`}
        >
          <Building2 className="w-4 h-4" />
          Enterprises ({businesses.length})
        </button>
        <button
          onClick={() => { setActiveTab('users'); setSearchTerm(''); }}
          className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'users'
              ? 'bg-primary-600 text-white shadow-sm'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
          }`}
        >
          <Users className="w-4 h-4" />
          Authorized Users ({users.length})
        </button>
        <button
          onClick={() => { setActiveTab('suppliers'); setSearchTerm(''); }}
          className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'suppliers'
              ? 'bg-primary-600 text-white shadow-sm'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
          }`}
        >
          <Truck className="w-4 h-4" />
          Suppliers ({suppliers.length})
        </button>
        <button
          onClick={() => { setActiveTab('products'); setSearchTerm(''); }}
          className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'products'
              ? 'bg-primary-600 text-white shadow-sm'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
          }`}
        >
          <Package className="w-4 h-4" />
          Products ({products.length})
        </button>
      </div>

      {/* Search Bar */}
      <div className="relative max-w-md">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder={`Search ${activeTab}...`}
          className="w-full pl-9 pr-4 py-2 bg-white border border-slate-200 rounded-lg text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500 shadow-sm"
        />
      </div>

      {loading ? (
        <LoadingSpinner message="Querying master data tables..." />
      ) : (
        <div className="bg-white rounded-xl border border-slate-200/90 shadow-sm overflow-hidden">
          {/* 1. Businesses Tab */}
          {activeTab === 'businesses' && (
            <div className="divide-y divide-slate-100">
              {businesses
                .filter((b) => b.business_name.toLowerCase().includes(searchTerm.toLowerCase()) || b.gstin?.toLowerCase().includes(searchTerm.toLowerCase()))
                .map((b) => (
                  <div key={b.business_id} className="p-6 hover:bg-slate-50/60 transition-colors flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <h3 className="text-base font-bold text-slate-900">{b.business_name}</h3>
                        <span className="text-[11px] font-semibold bg-primary-50 text-primary-700 px-2 py-0.5 rounded border border-primary-200">
                          {b.industry_type || 'Unspecified'}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 font-mono">
                        GSTIN: <span className="font-semibold text-slate-700">{b.gstin}</span>
                      </p>
                      <p className="text-xs text-slate-500 flex items-center gap-1.5 pt-1">
                        <MapPin className="w-3.5 h-3.5 text-slate-400" />
                        {b.address}
                      </p>
                    </div>
                    <div className="flex items-center gap-4 text-xs text-slate-500">
                      <span className="flex items-center gap-1">
                        <Phone className="w-3.5 h-3.5 text-slate-400" /> {b.phone}
                      </span>
                    </div>
                  </div>
                ))}
            </div>
          )}

          {/* 2. Users Tab */}
          {activeTab === 'users' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="py-3.5 px-6">User Name</th>
                    <th className="py-3.5 px-6">Email Address</th>
                    <th className="py-3.5 px-6">Associated Enterprise</th>
                    <th className="py-3.5 px-6">Role</th>
                    <th className="py-3.5 px-6">Phone</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {users
                    .filter((u) => u.name.toLowerCase().includes(searchTerm.toLowerCase()) || u.email.toLowerCase().includes(searchTerm.toLowerCase()))
                    .map((u) => (
                      <tr key={u.user_id} className="hover:bg-slate-50/60">
                        <td className="py-3.5 px-6 font-bold text-slate-900">{u.name}</td>
                        <td className="py-3.5 px-6 text-slate-600 font-mono">{u.email}</td>
                        <td className="py-3.5 px-6 text-slate-800 font-medium">{u.business_name || '—'}</td>
                        <td className="py-3.5 px-6">
                          <span className={`px-2 py-0.5 rounded text-[11px] font-bold uppercase tracking-wider ${
                            u.role === 'admin' ? 'bg-purple-50 text-purple-700 border border-purple-200' : 'bg-slate-100 text-slate-700'
                          }`}>
                            {u.role}
                          </span>
                        </td>
                        <td className="py-3.5 px-6 text-slate-500">{u.phone}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}

          {/* 3. Suppliers Tab */}
          {activeTab === 'suppliers' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="py-3.5 px-6">Supplier Name</th>
                    <th className="py-3.5 px-6">GSTIN</th>
                    <th className="py-3.5 px-6">Contact Person</th>
                    <th className="py-3.5 px-6">Contact Info</th>
                    <th className="py-3.5 px-6">City / Location</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {suppliers
                    .filter((s) => s.supplier_name.toLowerCase().includes(searchTerm.toLowerCase()) || s.gstin?.toLowerCase().includes(searchTerm.toLowerCase()))
                    .map((s) => (
                      <tr key={s.supplier_id} className="hover:bg-slate-50/60">
                        <td className="py-3.5 px-6 font-bold text-slate-900">{s.supplier_name}</td>
                        <td className="py-3.5 px-6 font-mono text-slate-600">{s.gstin}</td>
                        <td className="py-3.5 px-6 text-slate-800 font-medium">{s.contact_person}</td>
                        <td className="py-3.5 px-6 text-slate-500 font-mono">
                          {s.phone} • {s.email}
                        </td>
                        <td className="py-3.5 px-6 text-slate-500 truncate max-w-[200px]" title={s.address || ''}>
                          {s.address}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}

          {/* 4. Products Tab */}
          {activeTab === 'products' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="py-3.5 px-6">Product Description</th>
                    <th className="py-3.5 px-6">HSN / SAC Code</th>
                    <th className="py-3.5 px-6">Category</th>
                    <th className="py-3.5 px-6">Unit</th>
                    <th className="py-3.5 px-6">Associated Supplier</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {products
                    .filter((p) => p.product_name.toLowerCase().includes(searchTerm.toLowerCase()) || p.hsn_code?.toLowerCase().includes(searchTerm.toLowerCase()))
                    .map((p) => (
                      <tr key={p.product_id} className="hover:bg-slate-50/60">
                        <td className="py-3.5 px-6 font-bold text-slate-900">{p.product_name}</td>
                        <td className="py-3.5 px-6 font-mono font-medium text-primary-700 bg-primary-50/50 px-2 py-0.5 rounded w-max">
                          {p.hsn_code || '—'}
                        </td>
                        <td className="py-3.5 px-6">
                          <span className="px-2 py-0.5 rounded bg-slate-100 font-medium text-slate-700">
                            {p.category}
                          </span>
                        </td>
                        <td className="py-3.5 px-6 text-slate-500 uppercase">{p.unit}</td>
                        <td className="py-3.5 px-6 text-slate-700 font-medium">{p.supplier_name}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <AddBusinessModal
        isOpen={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        onSuccess={handleBusinessCreated}
      />
    </div>
  );
};
