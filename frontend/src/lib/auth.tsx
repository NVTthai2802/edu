"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  apiRequest,
  clearStoredSession,
  getStoredToken,
  getStoredUser,
  saveStoredSession,
} from "@/lib/api";

export interface AuthChild {
  id: string;
  student_code: string;
  full_name: string;
}

export interface AuthUser {
  id: string;
  username: string;
  email: string | null;
  full_name: string;
  roles: string[];
  permissions: string[];
  student_id: string | null;
  staff_id: string | null;
  parent_id: string | null;
  kid_mode: boolean;
  kid_mode_student: AuthChild | null;
  has_kid_pin: boolean;
  children: AuthChild[];
}

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  hasPermission: (perm: string) => boolean;
  hasAnyRole: (...roles: string[]) => boolean;
  loginWithPassword: (identifier: string, password: string) => Promise<AuthUser>;
  loginWithQr: (qrToken: string) => Promise<AuthUser>;
  enterKidMode: (studentId: string) => Promise<AuthUser>;
  exitKidModeWithPin: (pin: string) => Promise<AuthUser>;
  refreshMe: () => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function getHomeRouteForUser(user: AuthUser): string {
  if (user.kid_mode || user.roles.includes("student")) return "/student";
  if (user.roles.includes("parent")) return "/parent";
  if (user.roles.includes("homeroom_teacher") || user.roles.includes("subject_teacher")) {
    return "/teacher";
  }
  return "/admin";
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshMe = useCallback(async () => {
    const storedToken = getStoredToken();
    if (!storedToken) {
      setUser(null);
      setToken(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiRequest<AuthUser>("/api/v1/auth/me", { token: storedToken });
      setToken(storedToken);
      setUser(me);
      saveStoredSession(storedToken, me);
    } catch {
      clearStoredSession();
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const cachedUser = getStoredUser<AuthUser>();
    const cachedToken = getStoredToken();
    if (cachedUser && cachedToken) {
      setUser(cachedUser);
      setToken(cachedToken);
    }
    void refreshMe();
  }, [refreshMe]);

  const loginWithPassword = useCallback(async (identifier: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token?: string;
      user: AuthUser;
    }>("/api/v1/auth/login", {
      method: "POST",
      body: { identifier, password },
      token: null,
    });
    saveStoredSession(data.access_token, data.user, data.refresh_token);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const loginWithQr = useCallback(async (qrToken: string) => {
    const data = await apiRequest<{ access_token: string; user: AuthUser }>(
      "/api/v1/auth/qr-student-login",
      {
        method: "POST",
        body: { qr_token: qrToken },
        token: null,
      }
    );
    saveStoredSession(data.access_token, data.user);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const enterKidMode = useCallback(async (studentId: string) => {
    const data = await apiRequest<{ access_token: string; user: AuthUser }>(
      "/api/v1/auth/kid-mode/enter",
      {
        method: "POST",
        body: { student_id: studentId },
      }
    );
    saveStoredSession(data.access_token, data.user);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const exitKidModeWithPin = useCallback(async (pin: string) => {
    const data = await apiRequest<{ verified: boolean; access_token: string; user: AuthUser }>(
      "/api/v1/auth/verify-pin",
      {
        method: "POST",
        body: { pin },
      }
    );
    saveStoredSession(data.access_token, data.user);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(() => {
    clearStoredSession();
    setToken(null);
    setUser(null);
  }, []);

  const hasPermission = useCallback(
    (perm: string) => {
      if (!user) return false;
      if (user.roles.includes("admin_bgh")) return true;
      return user.permissions.includes(perm);
    },
    [user]
  );

  const hasAnyRole = useCallback(
    (...roles: string[]) => {
      if (!user) return false;
      return roles.some((r) => user.roles.includes(r));
    },
    [user]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        hasPermission,
        hasAnyRole,
        loginWithPassword,
        loginWithQr,
        enterKidMode,
        exitKidModeWithPin,
        refreshMe,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
