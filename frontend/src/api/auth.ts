import { api, tokenStore, USE_MOCKS } from "./client";
import type { Role } from "./enums";
import { mockUser } from "./mocks";
import type { Token, User } from "./types";

export async function login(email: string, password: string): Promise<User> {
  if (USE_MOCKS) {
    // drh@doxa.test logs in as DRH, manager@doxa.test as MANAGER, etc.
    const role = email.split("@")[0].toUpperCase() as Role;
    tokenStore.set(`mock:${role}`);
    return mockUser(role);
  }
  const { access_token, user } = await api.post<Token>("/auth/login", { email, password });
  tokenStore.set(access_token);
  return user;
}

export async function getMe(): Promise<User> {
  if (USE_MOCKS) return mockUser((tokenStore.get() ?? "").replace("mock:", "") as Role);
  return api.get<User>("/auth/me");
}

export function logout() {
  tokenStore.clear();
}
