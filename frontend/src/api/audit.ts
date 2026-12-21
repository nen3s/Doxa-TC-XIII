import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import { mockPage } from "./mocks";
import type { AuditLog, Id, Page } from "./types";

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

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

let mockAuditStore: AuditLog[] = [
  {
    id: "aud-1",
    actor_id: "u-mgr",
    actor_role: "MANAGER",
    action: "REQUEST_SUBMITTED",
    entity_type: "request",
    entity_id: "req-2",
    offer_id: null,
    application_id: null,
    offer_version: null,
    reason: null,
    metadata: { title: "Analyste Données Bancaires" },
    created_at: "2026-12-15T10:00:00Z",
  },
  {
    id: "aud-2",
    actor_id: "u-drh",
    actor_role: "DRH",
    action: "GRID_FROZEN",
    entity_type: "offer",
    entity_id: "off-1",
    offer_id: "off-1",
    application_id: null,
    offer_version: "v1.0",
    reason: "Grille validée et figée avant ouverture",
    metadata: { retention_expires_at: "2027-12-18T14:00:00Z" },
    created_at: "2026-12-18T14:00:00Z",
  },
  {
    id: "aud-3",
    actor_id: "u-rec",
    actor_role: "RECRUITER",
    action: "APPLICATION_EVALUATED",
    entity_type: "application",
    entity_id: "app-old",
    offer_id: "off-0",
    application_id: "app-old",
    offer_version: "v1.0",
    reason: "Dossier archivé > 1 an",
    metadata: { retention_expires_at: "2025-11-01T00:00:00Z", is_purged: true },
    created_at: "2024-11-01T09:00:00Z",
  },
];

export async function listAuditLogs(filters: AuditFilters = {}): Promise<Page<AuditLog>> {
  if (isMockMode()) return mockPage(mockAuditStore);
  return api.get<Page<AuditLog>>(withQuery("/audit-logs", { ...filters }));
}

export async function purgeExpiredApplications(): Promise<{ purged_count: number }> {
  if (isMockMode()) {
    const purgedEntry: AuditLog = {
      id: `aud-${Date.now()}`,
      actor_id: "u-drh",
      actor_role: "DRH",
      action: "RETENTION_PURGE",
      entity_type: "system",
      entity_id: "purge",
      offer_id: null,
      application_id: null,
      offer_version: null,
      reason: "Purge automatique rétention > 1 an",
      metadata: { purged_count: 1 },
      created_at: new Date().toISOString(),
    };
    mockAuditStore = [purgedEntry, ...mockAuditStore];
    return { purged_count: 1 };
  }
  return api.post<{ purged_count: number }>("/admin/retention/purge");
}
