"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { UserRole } from "@dineos/shared";
import { apiRequest, type TokenResponse, type UserProfile } from "@/lib/api-client";

export const ROLE_HOME_ROUTE: Record<UserRole, string> = {
  OWNER: "/owner",
  MANAGER: "/manager",
  WAITER: "/waiter",
  SUPER_ADMIN: "/admin",
};

interface OnboardPayload {
  restaurant_name: string;
  cuisine_type?: string | null;
  city?: string | null;
  branch_name: string;
  owner_full_name: string;
  owner_email: string;
  owner_phone?: string | null;
  owner_password: string;
}

interface AuthContextValue {
  user: UserProfile | null;
  accessToken: string | null;
  initializing: boolean;
  login: (email: string, password: string) => Promise<UserProfile>;
  onboardRestaurant: (payload: OnboardPayload) => Promise<UserProfile>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<boolean>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const SESSION_HINT_KEY = "dineos_has_session";

function setSessionHint(present: boolean) {
  try {
    if (present) {
      window.localStorage.setItem(SESSION_HINT_KEY, "1");
    } else {
      window.localStorage.removeItem(SESSION_HINT_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

function hasSessionHint(): boolean {
  try {
    return window.localStorage.getItem(SESSION_HINT_KEY) === "1";
  } catch {
    return false;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  // Kept strictly in memory (never localStorage) to reduce XSS token theft risk.
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [initializing, setInitializing] = useState(true);

  const refreshSession = useCallback(async (): Promise<boolean> => {
    try {
      const data = await apiRequest<TokenResponse>("/auth/refresh", {
        method: "POST",
      });
      setAccessToken(data.access_token);
      setUser(data.user);
      setSessionHint(true);
      return true;
    } catch {
      setAccessToken(null);
      setUser(null);
      setSessionHint(false);
      return false;
    }
  }, []);

  useEffect(() => {
    let active = true;
    if (!hasSessionHint()) {
      setInitializing(false);
      return;
    }
    void refreshSession().finally(() => {
      if (active) setInitializing(false);
    });
    return () => {
      active = false;
    };
  }, [refreshSession]);

  const login = useCallback(async (email: string, password: string): Promise<UserProfile> => {
    const data = await apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setAccessToken(data.access_token);
    setUser(data.user);
    setSessionHint(true);
    return data.user;
  }, []);

  const onboardRestaurant = useCallback(async (payload: OnboardPayload): Promise<UserProfile> => {
    const data = await apiRequest<TokenResponse>("/auth/onboard-restaurant", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setSessionHint(true);
    setAccessToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await apiRequest("/auth/logout", {
        method: "POST",
        accessToken,
      });
    } finally {
      setSessionHint(false);
      setAccessToken(null);
      setUser(null);
    }
  }, [accessToken]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      initializing,
      login,
      onboardRestaurant,
      logout,
      refreshSession,
    }),
    [user, accessToken, initializing, login, onboardRestaurant, logout, refreshSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
