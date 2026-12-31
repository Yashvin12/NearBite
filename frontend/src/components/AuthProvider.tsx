"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { ApiError, fetchCurrentUser, isPreviewMode, loginUser, registerUser } from "@/lib/api";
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

function safeStorageGet(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch (err) {
    console.warn("Unable to read auth token from localStorage", err);
    return null;
  }
}

function safeStorageSet(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch (err) {
    console.warn("Unable to persist auth token to localStorage", err);
  }
}

function safeStorageRemove(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch (err) {
    console.warn("Unable to remove auth token from localStorage", err);
  }
}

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
      const stored = safeStorageGet(STORAGE_TOKEN_KEY);
      if (!stored) {
        if (!cancelled) setIsLoading(false);
        return;
      }
      try {
        const me = await fetchCurrentUser(stored);
        if (!cancelled) {
          setToken(stored);
          setUser(me);
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          safeStorageRemove(STORAGE_TOKEN_KEY);
        } else {
          console.warn("Session restoration deferred due to transient error", err);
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
    safeStorageSet(STORAGE_TOKEN_KEY, nextToken);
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
    safeStorageRemove(STORAGE_TOKEN_KEY);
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
