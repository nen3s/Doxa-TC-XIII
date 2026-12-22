import { api, USE_MOCKS, withQuery } from "./client";
import type { Role } from "./enums";
import { ALL_MOCK_USERS, delay } from "./mockStore";
import type { User } from "./types";

export async function listUsers(filters: { role?: Role; skill?: string; department?: string } = {}): Promise<User[]> {
  if (USE_MOCKS) {
    await delay(100);
    return ALL_MOCK_USERS.filter((u) => {
      if (filters.role && u.role !== filters.role) return false;
      if (filters.department && u.department !== filters.department) return false;
      if (filters.skill && !u.skills.some((s) => s.toLowerCase().includes(filters.skill!.toLowerCase()))) return false;
      return true;
    });
  }
  return api.get(withQuery("/users", { ...filters }));
}
