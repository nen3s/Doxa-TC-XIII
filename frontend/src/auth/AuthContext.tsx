import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getMe, login as apiLogin, loginDemoRole, logout as apiLogout } from "@/api/auth";
import { tokenStore } from "@/api/client";
import type { Role } from "@/api/enums";
import type { User } from "@/api/types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  switchDemoRole: (role: Exclude<Role, "CANDIDATE">) => User;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(() => Boolean(tokenStore.get()));
  const queryClient = useQueryClient();

  useEffect(() => {
    const token = tokenStore.get();
    if (!token) return;
    let active = true;
    getMe()
      .then((me) => {
        if (active) setUser(me);
      })
      .catch(() => {
        tokenStore.clear();
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const next = await apiLogin(email, password);
      queryClient.clear();
      setUser(next);
      return next;
    },
    [queryClient]
  );

  const switchDemoRole = useCallback(
    (role: Exclude<Role, "CANDIDATE">) => {
      const next = loginDemoRole(role);
      queryClient.clear();
      setUser(next);
      return next;
    },
    [queryClient]
  );

  const logout = useCallback(() => {
    apiLogout();
    queryClient.clear();
    setUser(null);
  }, [queryClient]);

  return (
    <AuthContext.Provider value={{ user, loading, login, switchDemoRole, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
