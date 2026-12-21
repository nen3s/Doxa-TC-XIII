import { api, USE_MOCKS, withQuery } from "./client";
import { delay, getActiveMockUser, mockDb, pushAudit } from "./mockStore";
import type { AuditLog, Id, Page } from "./types";

export interface AuditFilters {
  offer_id?: Id;
  application_id?: Id;
  actor_id?: Id;
  action?: string;
  from?: string;
  to?: string;
  page?: number;
  size?: number;
}

export async function listAuditLogs(filters: AuditFilters = {}): Promise<Page<AuditLog>> {
  if (USE_MOCKS) {
    await delay(140);
    const items = mockDb.auditLogs.filter((l) => {
      if (filters.offer_id && l.offer_id !== filters.offer_id) return false;
      if (filters.action && !l.action.toLowerCase().includes(filters.action.toLowerCase())) return false;
      if (filters.actor_id && l.actor_id !== filters.actor_id) return false;
      return true;
    });
    return { items, total: items.length, page: filters.page ?? 1, size: filters.size ?? 50 };
  }
  return api.get(withQuery("/audit-logs", { ...filters }));
}

export async function runRetentionPurge(): Promise<{ purged_count: number }> {
  if (USE_MOCKS) {
    await delay(260);
    const now = Date.now();
    let count = 0;
    for (const app of mockDb.applications) {
      if (!app.is_purged && app.retention_expires_at && new Date(app.retention_expires_at).getTime() < now) {
        app.is_purged = true;
        count += 1;
      }
    }
    const user = getActiveMockUser();
    pushAudit(user, "RETENTION_PURGE", "system", "retention", { reason: `Purge manuelle déclenchée (${count} dossier(s)).` });
    return { purged_count: count };
  }
  return api.post("/admin/retention/purge");
}
