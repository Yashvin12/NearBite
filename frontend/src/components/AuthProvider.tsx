"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { fetchCurrentUser, isPreviewMode, loginUser, registerUser } from "@/lib/api";
import type { AuthUser, RegisterInput } from "@/types/auth";

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  login: (identifier: string, password: string) => Promise<AuthUser>;
  register: (input: RegisterInput) => Promise<AuthUser>;
  logout: () => void;
}

const STORAGE_TOKEN_KEY = "nearbite_access_token_v1";
const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function restoreSession() {
      if (isPreviewMode()) {
        if (!cancelled) setIsLoading(false);
        return;
      }
      try {
        const stored = window.localStorage.getItem(STORAGE_TOKEN_KEY);
        if (!stored) {
          if (!cancelled) setIsLoading(false);
          return;
        }
        const me = await fetchCurrentUser(stored);
        if (!cancelled) {
          setToken(stored);
          setUser(me);
        }
      } catch {
        try {
          window.localStorage.removeItem(STORAGE_TOKEN_KEY);
        } catch {
          // Ignore storage errors
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, []);

  const persistSession = useCallback((nextToken: string, nextUser: AuthUser) => {
    setToken(nextToken);
    setUser(nextUser);
    try {
      window.localStorage.setItem(STORAGE_TOKEN_KEY, nextToken);
    } catch {
      // Ignore storage errors
    }
  }, []);

  const login = useCallback(
    async (identifier: string, password: string): Promise<AuthUser> => {
      const res = await loginUser(identifier, password);
      persistSession(res.access_token, res.user);
      return res.user;
    },
    [persistSession],
  );

  const register = useCallback(
    async (input: RegisterInput): Promise<AuthUser> => {
      const res = await registerUser(input);
      persistSession(res.access_token, res.user);
      return res.user;
    },
    [persistSession],
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    try {
      window.localStorage.removeItem(STORAGE_TOKEN_KEY);
    } catch {
      // Ignore storage errors
    }
  }, []);

  const value = useMemo(
    () => ({ user, token, isLoading, login, register, logout }),
    [user, token, isLoading, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
