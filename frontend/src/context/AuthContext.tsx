import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, tokenStorage } from "../api/client";
import type { Organization, TokenResponse, User } from "../types";

interface AuthContextValue {
  user: User | null;
  organizations: Organization[];
  activeOrg: Organization | null;
  loading: boolean;
  setActiveOrgId: (id: string) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);
const ACTIVE_ORG_KEY = "deployflow_active_org_id";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(
    localStorage.getItem(ACTIVE_ORG_KEY)
  );
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    const token = tokenStorage.getAccess();
    if (!token) {
      setUser(null);
      setOrganizations([]);
      setLoading(false);
      return;
    }
    try {
      const [me, orgs] = await Promise.all([
        apiRequest<User>("/auth/me"),
        apiRequest<Organization[]>("/organizations"),
      ]);
      setUser(me);
      setOrganizations(orgs);
      if (orgs.length > 0) {
        const stored = localStorage.getItem(ACTIVE_ORG_KEY);
        const match = orgs.find((o) => o.id === stored) ?? orgs[0];
        setActiveOrgIdState(match.id);
        localStorage.setItem(ACTIVE_ORG_KEY, match.id);
      }
    } catch {
      tokenStorage.clear();
      setUser(null);
      setOrganizations([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  const setActiveOrgId = (id: string) => {
    setActiveOrgIdState(id);
    localStorage.setItem(ACTIVE_ORG_KEY, id);
  };

  const login = async (email: string, password: string) => {
    const tokens = await apiRequest<TokenResponse>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      },
      false
    );
    tokenStorage.setTokens(tokens.access_token, tokens.refresh_token);
    setLoading(true);
    await loadSession();
  };

  const register = async (email: string, fullName: string, password: string) => {
    await apiRequest<User>(
      "/auth/register",
      {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, password }),
      },
      false
    );
    await login(email, password);
  };

  const logout = async () => {
    const refresh = tokenStorage.getRefresh();
    if (refresh) {
      try {
        await apiRequest<void>("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refresh }),
        });
      } catch {
        // clear locally regardless
      }
    }
    tokenStorage.clear();
    localStorage.removeItem(ACTIVE_ORG_KEY);
    setUser(null);
    setOrganizations([]);
    setActiveOrgIdState(null);
  };

  const activeOrg = organizations.find((o) => o.id === activeOrgId) ?? organizations[0] ?? null;

  return (
    <AuthContext.Provider
      value={{
        user,
        organizations,
        activeOrg,
        loading,
        setActiveOrgId,
        login,
        register,
        logout,
        refreshProfile: loadSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
