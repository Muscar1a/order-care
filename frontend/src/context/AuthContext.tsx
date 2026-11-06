import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import type { Principal, Role } from '../types';
import { authApi } from '../api';
import { hashPasswordForTransit } from '../utils/crypto';

interface AuthContextType {
  user: Principal | null;
  role: Role | null;
  isLoading: boolean;
  error: string | null;
  login: (emailOrUsername: string, rawPassword: string) => Promise<void>;
  register: (email: string, rawPassword: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<Principal | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refreshUser = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);
      const res = await authApi.getMe();
      setUser(res);
    } catch {
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (emailOrUsername: string, rawPassword: string) => {
    try {
      setIsLoading(true);
      setError(null);
      const digest = await hashPasswordForTransit(rawPassword);
      const res = await authApi.login(emailOrUsername, digest);
      setUser(res);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Đăng nhập thất bại.';
      setError(msg);
      throw err;
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (email: string, rawPassword: string, fullName: string) => {
    try {
      setIsLoading(true);
      setError(null);
      const digest = await hashPasswordForTransit(rawPassword);
      const res = await authApi.register(email, digest, fullName);
      setUser(res);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Đăng ký thất bại.';
      setError(msg);
      throw err;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    try {
      setIsLoading(true);
      await authApi.logout();
    } catch {
      // Ignore
    } finally {
      setUser(null);
      setIsLoading(false);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        role: user?.role || null,
        isLoading,
        error,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
