import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import type { Role } from "./enums";
import { mockUser } from "./mocks";
import type { TokenOut, User } from "./types";

export async function login(email: string, password: string): Promise<User> {
  if (USE_MOCKS) {
    const prefix = email.split("@")[0].toUpperCase();
    const roleMap: Record<string, Role> = {
      MANAGER: "MANAGER",
      DRH: "DRH",
      RECRUITER: "RECRUITER",
      COORDINATOR: "INTERNAL_EVALUATOR",
      INTERNAL_EVALUATOR: "INTERNAL_EVALUATOR",
      EVALUATOR: "OPERATIONAL_EVALUATOR",
      OPERATIONAL_EVALUATOR: "OPERATIONAL_EVALUATOR",
    };
    const role = roleMap[prefix] ?? "MANAGER";
    tokenStore.set(`mock:${role}`);
    return mockUser(role);
  }
  const { access_token, user } = await api.post<TokenOut>("/auth/login", { email, password });
  tokenStore.set(access_token);
  return user;
}

export async function getMe(): Promise<User> {
  if (USE_MOCKS) {
    const raw = tokenStore.get() ?? "";
    const role = (raw.replace("mock:", "") || "MANAGER") as Role;
    return mockUser(role);
  }
  return api.get<User>("/auth/me");
}

export async function listUsers(role?: Role, skill?: string): Promise<User[]> {
  if (USE_MOCKS) return [mockUser(role ?? "OPERATIONAL_EVALUATOR")];
  return api.get<User[]>(withQuery("/users", { role, skill }));
}

export function logout() {
  tokenStore.clear();
}
