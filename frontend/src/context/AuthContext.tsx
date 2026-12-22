import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { apiClient, registerUnauthorizedHandler } from '@/lib/api/client';
import { endpoints } from '@/lib/api/endpoints';
import { tokenStorage } from '@/lib/auth/tokenStorage';
import { queryClient } from '@/lib/query/queryClient';
import type { LoginRequest, TokenResponse, UserRead } from '@/types/auth';

interface AuthContextValue {
  user: UserRead | null;
  isAuthenticated: boolean;
  isInitializing: boolean;
  login: (credentials: LoginRequest, keepSignedIn: boolean) => Promise<UserRead>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserRead | null>(null);
  const [isInitializing, setIsInitializing] = useState<boolean>(() => Boolean(tokenStorage.get()));

  const logout = useCallback(() => {
    tokenStorage.clear();
    setUser(null);
    queryClient.clear();
  }, []);

  const refreshUser = useCallback(async () => {
    const token = tokenStorage.get();
    if (!token) {
      setUser(null);
      setIsInitializing(false);
      return;
    }

    try {
      const me = await apiClient.get<UserRead>(endpoints.auth.me);
      setUser(me);
    } catch {
      tokenStorage.clear();
      setUser(null);
    } finally {
      setIsInitializing(false);
    }
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(logout);
  }, [logout]);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (credentials: LoginRequest, keepSignedIn: boolean) => {
    const response = await apiClient.post<TokenResponse>(endpoints.auth.login, credentials, {
      skipAuth: true,
    });
    tokenStorage.set(response.access_token, keepSignedIn);
    setUser(response.user);
    return response.user;
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isInitializing,
      login,
      logout,
      refreshUser,
    }),
    [user, isInitializing, login, logout, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
