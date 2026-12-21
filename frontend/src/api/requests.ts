import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import type { RequestStatus } from "./enums";
import { mockPage } from "./mocks";
import type { Id, NewRequest, Page, RecruitmentRequest, RequestPatch } from "./types";

export type ReviewDecision = "APPROVED" | "NEEDS_CLARIFICATION" | "REFUSED";

export interface RequestFilters {
  status?: RequestStatus;
  department?: string;
  page?: number;
  size?: number;
}

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

// In-memory mock store for interactive demo without backend
let mockRequestsStore: RecruitmentRequest[] = [
  {
    id: "req-1",
    requester_id: "mock-manager",
    department: "Commercial Ouest",
    title: "Chargé de comptes B2B",
    reason: "WORKLOAD",
    locations: ["Oran", "Tlemcen"],
    headcount: 2,
    target_date: "2027-03-31",
    missions: "Développer et suivre le portefeuille clients grands comptes sur la région Ouest.",
    must_have_skills: ["Négociation B2B", "Français courant"],
    learnable_skills: ["CRM interne", "Power BI"],
    proposed_criteria: [
      { label: "Maîtrise négociation B2B", category: "TECH", weight: 40, max_score: 20 },
      { label: "Raisonnement commercial", category: "REASONING", weight: 35, max_score: 20 },
      { label: "Communication & posture", category: "SOFT", weight: 25, max_score: 20 },
    ],
    status: "NEEDS_CLARIFICATION",
    drh_comment: "Merci de préciser si l'anglais est indispensable et de détailler les déplacements.",
    created_at: "2026-12-19T09:00:00Z",
    updated_at: "2026-12-20T11:30:00Z",
  },
  {
    id: "req-2",
    requester_id: "mock-manager",
    department: "Data & BI",
    title: "Analyste Données Bancaires",
    reason: "CREATION",
    locations: ["Alger"],
    headcount: 1,
    target_date: "2027-02-15",
    missions: "Concevoir des tableaux de bord Power BI et fiabiliser les indicateurs de risque.",
    must_have_skills: ["Power BI", "SQL", "Secteur bancaire"],
    learnable_skills: ["Python"],
    proposed_criteria: [
      { label: "Expérience Power BI & SQL", category: "TECH", weight: 50, max_score: 20 },
      { label: "Analyse & rigueur", category: "REASONING", weight: 30, max_score: 20 },
      { label: "Restitution métier", category: "SOFT", weight: 20, max_score: 20 },
    ],
    status: "APPROVED",
    drh_comment: null,
    created_at: "2026-12-15T10:00:00Z",
    updated_at: "2026-12-18T14:00:00Z",
  },
];

export async function listRequests(filters: RequestFilters = {}): Promise<Page<RecruitmentRequest>> {
  if (isMockMode()) {
    const items = filters.status
      ? mockRequestsStore.filter((r) => r.status === filters.status)
      : mockRequestsStore;
    return mockPage(items);
  }
  return api.get(withQuery("/requests", { ...filters }));
}

export async function getRequest(id: Id): Promise<RecruitmentRequest> {
  if (isMockMode()) {
    const found = mockRequestsStore.find((r) => r.id === id) ?? mockRequestsStore[0];
    return found;
  }
  return api.get(`/requests/${id}`);
}

export async function createRequest(data: NewRequest): Promise<RecruitmentRequest> {
  if (isMockMode()) {
    const created: RecruitmentRequest = {
      id: `req-${Date.now()}`,
      requester_id: "mock-manager",
      department: data.department ?? "Direction Technique",
      title: data.title,
      reason: data.reason,
      locations: data.locations,
      headcount: data.headcount,
      target_date: data.target_date ?? null,
      missions: data.missions,
      must_have_skills: data.must_have_skills,
      learnable_skills: data.learnable_skills ?? [],
      proposed_criteria: data.proposed_criteria,
      status: data.submit ? "SUBMITTED" : "DRAFT",
      drh_comment: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    mockRequestsStore = [created, ...mockRequestsStore];
    return created;
  }
  return api.post("/requests", data);
}

export async function updateRequest(id: Id, data: RequestPatch): Promise<RecruitmentRequest> {
  if (isMockMode()) {
    mockRequestsStore = mockRequestsStore.map((r) =>
      r.id === id
        ? {
            ...r,
            ...data,
            status: data.submit ? "SUBMITTED" : r.status,
            updated_at: new Date().toISOString(),
          }
        : r,
    );
    return getRequest(id);
  }
  return api.patch(`/requests/${id}`, data);
}

export async function reviewRequest(
  id: Id,
  decision: ReviewDecision,
  comment?: string,
): Promise<RecruitmentRequest> {
  if (isMockMode()) {
    mockRequestsStore = mockRequestsStore.map((r) =>
      r.id === id
        ? { ...r, status: decision, drh_comment: comment ?? null, updated_at: new Date().toISOString() }
        : r,
    );
    return getRequest(id);
  }
  return api.post(`/requests/${id}/review`, { decision, comment });
}
