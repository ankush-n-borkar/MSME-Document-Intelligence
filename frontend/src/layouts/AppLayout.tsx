import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  UploadCloud,
  Files,
  CheckSquare,
  Building2,
  BarChart3,
  Sparkles,
  Search,
  Plus,
  ShieldCheck,
  ChevronDown,
  Bell,
} from 'lucide-react';
import { api } from '@/services/api';
import { AppUser, Business } from '@/types';
import {
  ACTIVE_BUSINESS_EVENT,
  BUSINESSES_UPDATED_EVENT,
  getActiveBusinessId,
  setActiveBusinessId,
} from '@/utils/activeBusiness';

export const AppLayout: React.FC = () => {
  const navigate = useNavigate();
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [users, setUsers] = useState<AppUser[]>([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState<number | undefined>(getActiveBusinessId());
  const [globalSearch, setGlobalSearch] = useState('');

  useEffect(() => {
    let active = true;
    const loadDirectory = () => {
      Promise.all([api.getBusinesses(), api.getUsers()]).then(([businessRows, userRows]) => {
        if (!active) return;
        setBusinesses(businessRows);
        setUsers(userRows);
        const stored = getActiveBusinessId();
        const selected = businessRows.some((business) => business.business_id === stored)
          ? stored
          : businessRows[0]?.business_id;
        if (selected !== undefined) {
          setSelectedBusinessId(selected);
          setActiveBusinessId(selected);
        }
      }).catch(() => {
        if (active) setBusinesses([]);
      });
    };

    loadDirectory();
    const onActiveBusinessChanged = (event: Event) => {
      const id = (event as CustomEvent<number>).detail;
      if (id) setSelectedBusinessId(id);
    };
    const onBusinessesUpdated = () => loadDirectory();

    window.addEventListener(ACTIVE_BUSINESS_EVENT, onActiveBusinessChanged);
    window.addEventListener(BUSINESSES_UPDATED_EVENT, onBusinessesUpdated);
    return () => {
      active = false;
      window.removeEventListener(ACTIVE_BUSINESS_EVENT, onActiveBusinessChanged);
      window.removeEventListener(BUSINESSES_UPDATED_EVENT, onBusinessesUpdated);
    };
  }, []);

  const selectedBusinessUser = users.find((user) => user.business_id === selectedBusinessId);

  const handleGlobalSearch = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter' && globalSearch.trim()) {
      navigate(`/documents?search=${encodeURIComponent(globalSearch.trim())}`);
    }
  };

  const navItems = [
    { label: 'Dashboard', to: '/', icon: LayoutDashboard },
    { label: 'Upload Document', to: '/upload', icon: UploadCloud },
    { label: 'Documents', to: '/documents', icon: Files },
    { label: 'Review Queue', to: '/review', icon: CheckSquare },
    { label: 'Business Management', to: '/business', icon: Building2 },
    { label: 'Analytics', to: '/analytics', icon: BarChart3 },
  ];

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Sidebar */}
      <aside className="w-64 bg-navy-950 text-slate-300 flex flex-col shrink-0 border-r border-slate-800">
        {/* Brand */}
        <div className="h-16 px-6 flex items-center gap-3 border-b border-slate-800">
          <div className="w-9 h-9 rounded-xl bg-primary-600 flex items-center justify-center text-white shadow-md shadow-primary-900/30">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <span className="text-base font-bold text-white tracking-tight flex items-center gap-1.5">
              DocuMind
            </span>
            <span className="text-[10px] text-primary-400 font-medium uppercase tracking-wider block">
              Document Intelligence
            </span>
          </div>
        </div>

        {/* Navigation items */}
        <div className="px-3 py-6 flex-1 space-y-1">
          <div className="px-3 mb-2 text-[11px] font-semibold tracking-wider uppercase text-slate-400">
            Core Workspace
          </div>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-primary-600 text-white shadow-sm shadow-primary-950/20'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/70'
                }`
              }
            >
              <item.icon className="w-4 h-4 shrink-0" />
              {item.label}
            </NavLink>
          ))}
        </div>

        {/* Database & academic info */}
        <div className="p-4 border-t border-slate-800 bg-navy-900/40 text-xs text-slate-400">
          <div className="flex items-center gap-2 mb-2">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span className="font-semibold text-slate-300">Hybrid Architecture</span>
          </div>
          <p className="text-[11px] text-slate-400 leading-relaxed">
            PostgreSQL 3NF + MongoDB OCR Snapshots
          </p>
          <div className="mt-3 pt-3 border-t border-slate-800/80 text-[10px] text-slate-400">
            DBMS Project • RVCE CD252IA
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Navbar */}
        <header className="h-16 bg-white border-b border-slate-200 px-8 flex items-center justify-between shrink-0 shadow-sm z-10">
          {/* Search bar & Active enterprise */}
          <div className="flex items-center gap-6">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={globalSearch}
                onChange={(event) => setGlobalSearch(event.target.value)}
                onKeyDown={handleGlobalSearch}
                placeholder="Search documents, invoices, suppliers..."
                className="pl-9 pr-4 py-1.5 bg-slate-100/80 border border-slate-200 rounded-lg text-xs w-64 focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500 transition-all placeholder:text-slate-400 text-slate-800"
              />
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-600 font-semibold">Active Business:</span>
              <select
                value={selectedBusinessId || ''}
                onChange={(event) => {
                  const id = Number(event.target.value);
                  setSelectedBusinessId(id);
                  setActiveBusinessId(id);
                }}
                className="bg-slate-50 border border-slate-200 text-slate-800 rounded-md py-1 px-2.5 font-medium text-xs focus:outline-none focus:border-primary-500"
              >
                {businesses.length === 0 && <option value="">No businesses available</option>}
                {businesses.map((business) => (
                  <option key={business.business_id} value={business.business_id}>{business.business_name}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Quick upload & user profile */}
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/upload')}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              Upload Document
            </button>

            <div className="h-5 w-px bg-slate-200 mx-1" />

            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-full bg-slate-800 text-white flex items-center justify-center font-bold text-xs shadow-sm">
                RS
              </div>
              <div className="hidden md:block text-left text-xs">
                <span className="font-semibold text-slate-900 block leading-tight">{selectedBusinessUser?.name || 'Local demo'}</span>
                <span className="text-[11px] text-slate-500 font-normal">{selectedBusinessUser?.role || 'No sign-in'}</span>
              </div>
            </div>
          </div>
        </header>

        {/* Main Routed Page Content */}
        <main className="flex-1 overflow-y-auto p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
