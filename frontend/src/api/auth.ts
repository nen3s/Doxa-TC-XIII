import { api, tokenStore, USE_MOCKS } from "./client";
import type { Role } from "./enums";
import { DEMO_USERS, delay } from "./mockStore";
import type { Token, User } from "./types";

export async function login(email: string, password: string): Promise<User> {
  if (USE_MOCKS) {
    await delay(180);
    const normalized = email.trim().toLowerCase();
    const matched = Object.values(DEMO_USERS).find(
      (u) => u.email.toLowerCase() === normalized || normalized.startsWith(u.role.toLowerCase())
    );
    const user = matched ?? DEMO_USERS.MANAGER;
    tokenStore.set(`mock:${user.role}`);
    return user;
  }
  const { access_token, user } = await api.post<Token>("/auth/login", { email, password });
  tokenStore.set(access_token);
  return user;
}

export function loginDemoRole(role: Exclude<Role, "CANDIDATE">): User {
  const user = DEMO_USERS[role];
  tokenStore.set(`mock:${role}`);
  return user;
}

export async function getMe(): Promise<User> {
  if (USE_MOCKS) {
    const raw = tokenStore.get() ?? "";
    const role = raw.replace("mock:", "") as Exclude<Role, "CANDIDATE">;
    const user = DEMO_USERS[role];
    if (!user) throw new Error("Unauthenticated");
    return user;
  }
  return api.get<User>("/auth/me");
}

export function logout() {
  tokenStore.clear();
}
