import { api, USE_MOCKS, withQuery } from "./client";
import { mockAudit, mockPage } from "./mocks";
import type { AuditLog, Id, Page } from "./types";

export interface AuditFilters {
  offer_id?: Id;
  application_id?: Id;
  actor_id?: Id;
  action?: string;
  from?: string; // with timezone, e.g. 2026-12-20T00:00:00Z
  to?: string;
  page?: number;
  size?: number;
}

export async function listAuditLogs(filters: AuditFilters = {}): Promise<Page<AuditLog>> {
  if (USE_MOCKS) return mockPage(mockAudit);
  return api.get(withQuery("/audit-logs", { ...filters }));
}
