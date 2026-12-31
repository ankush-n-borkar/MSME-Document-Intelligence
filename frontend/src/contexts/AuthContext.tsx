import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { AUTH_EXPIRED_EVENT, api, getStoredToken, setStoredToken } from '@/services/api';
import { AppUser, UserRole } from '@/types';

interface AuthContextValue {
  user: AppUser | null;
  loading: boolean;
  needsSetup: boolean;
  login: (email: string, password: string, rememberMe: boolean) => Promise<AppUser>;
  setupAdmin: (payload: {
    name: string;
    email: string;
    password: string;
    business_id?: number;
    phone?: string;
  }) => Promise<AppUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  hasRole: (...roles: UserRole[]) => boolean;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AppUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [needsSetup, setNeedsSetup] = useState(false);

  const bootstrap = useCallback(async () => {
    setLoading(true);
    try {
      const token = getStoredToken();
      if (token) {
        try {
          const me = await api.getMe();
          setUser(me);
          setNeedsSetup(false);
          return;
        } catch {
          setStoredToken(null);
        }
      }
      const status = await api.getSetupStatus();
      setNeedsSetup(status.needs_setup);
      setUser(null);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    bootstrap();
    const onExpired = () => {
      setUser(null);
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, [bootstrap]);

  const login = useCallback(async (email: string, password: string, rememberMe: boolean) => {
    const res = await api.login({ email, password, remember_me: rememberMe });
    setStoredToken(res.access_token, rememberMe);
    setUser(res.user);
    setNeedsSetup(false);
    return res.user;
  }, []);

  const setupAdmin = useCallback(
    async (payload: {
      name: string;
      email: string;
      password: string;
      business_id?: number;
      phone?: string;
    }) => {
      const res = await api.setupInitialAdmin(payload);
      setStoredToken(res.access_token, true);
      setUser(res.user);
      setNeedsSetup(false);
      return res.user;
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      if (getStoredToken()) {
        await api.logout();
      }
    } catch {
      // Clear local session regardless
    } finally {
      setStoredToken(null);
      setUser(null);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const me = await api.getMe();
    setUser(me);
  }, []);

  const hasRole = useCallback(
    (...roles: UserRole[]) => Boolean(user && roles.includes(user.role)),
    [user],
  );

  const hasPermission = useCallback(
    (permission: string) => Boolean(user?.permissions?.includes(permission)),
    [user],
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        needsSetup,
        login,
        setupAdmin,
        logout,
        refreshUser,
        hasRole,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
