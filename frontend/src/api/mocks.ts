// Re-export legacy helper names backed by the live mockStore
import { DEMO_USERS, mockDb } from "./mockStore";
import type { Role } from "./enums";
import type { AuditLog, Notification, Page, Ranking, RecruitmentRequest, User } from "./types";

export function mockPage<T>(items: T[]): Page<T> {
  return { items, total: items.length, page: 1, size: 20 };
}

export function mockUser(role: Role): User {
  if (role === "CANDIDATE") {
    return { id: "c-sarah", email: "sarah.benmerabet@mail.dz", full_name: "Sarah Benmerabet", role: "CANDIDATE", skills: [] };
  }
  return DEMO_USERS[role];
}

export const mockRequest: RecruitmentRequest = mockDb.requests[0];

export const mockRanking: Ranking = {
  offer_id: "off-1",
  candidates: [],
};

export const mockAudit: AuditLog[] = mockDb.auditLogs;

export const mockNotifications: Notification[] = mockDb.notifications;
