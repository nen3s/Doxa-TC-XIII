import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { Role } from "@/api/enums";
import { getMe, login as apiLogin, logout as apiLogout } from "@/api/auth";
import { tokenStore } from "@/api/client";
import { mockUser } from "@/api/mocks";
import type { User } from "@/api/types";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<User>;
  loginDemo: (role: Role) => User;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function getInitialUser(): User | null {
  const token = tokenStore.get();
  if (token && token.startsWith("mock:")) {
    const role = (token.replace("mock:", "") || "MANAGER") as Role;
    return mockUser(role);
  }
  return null;
}

function getInitialLoading(): boolean {
  const token = tokenStore.get();
  return Boolean(token && !token.startsWith("mock:"));
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(getInitialUser);
  const [isLoading, setIsLoading] = useState<boolean>(getInitialLoading);

  useEffect(() => {
    const token = tokenStore.get();
    if (!token || token.startsWith("mock:")) return;
    getMe()
      .then(setUser)
      .catch(() => {
        tokenStore.clear();
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const loggedIn = await apiLogin(email, password);
    setUser(loggedIn);
    return loggedIn;
  }, []);

  const loginDemo = useCallback((role: Role) => {
    tokenStore.set(`mock:${role}`);
    const demoUser = mockUser(role);
    setUser(demoUser);
    return demoUser;
  }, []);

  const logout = useCallback(() => {
    apiLogout();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, isLoading, login, loginDemo, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
