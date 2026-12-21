import { api, ApiError, USE_MOCKS, withQuery } from "./client";
import type { RequestStatus } from "./enums";
import { delay, getActiveMockUser, mockDb, nextId, pushAudit, pushNotif } from "./mockStore";
import type { Id, NewRequest, Page, RecruitmentRequest, RequestPatch } from "./types";

export type ReviewDecision = "APPROVED" | "NEEDS_CLARIFICATION" | "REFUSED";

export interface RequestFilters {
  status?: RequestStatus;
  department?: string;
  page?: number;
  size?: number;
}

export async function listRequests(filters: RequestFilters = {}): Promise<Page<RecruitmentRequest>> {
  if (USE_MOCKS) {
    await delay(160);
    const items = mockDb.requests.filter((r) => {
      if (filters.status && r.status !== filters.status) return false;
      if (filters.department && r.department !== filters.department) return false;
      return true;
    });
    return { items, total: items.length, page: filters.page ?? 1, size: filters.size ?? 20 };
  }
  return api.get(withQuery("/requests", { ...filters }));
}

export async function getRequest(id: Id): Promise<RecruitmentRequest> {
  if (USE_MOCKS) {
    await delay(120);
    const req = mockDb.requests.find((r) => r.id === id);
    if (!req) throw new ApiError(404, "Demande introuvable");
    return req;
  }
  return api.get(`/requests/${id}`);
}

export async function createRequest(data: NewRequest): Promise<RecruitmentRequest> {
  if (USE_MOCKS) {
    await delay(200);
    const user = getActiveMockUser();
    const sum = data.proposed_criteria.reduce((a, c) => a + c.weight, 0);
    if (sum !== 100) throw new ApiError(422, "La somme des poids de la grille doit être égale à 100 %.");
    const created: RecruitmentRequest = {
      id: nextId("req"),
      requester_id: user.id,
      requester_name: user.full_name,
      department: data.department ?? user.department ?? "Ingénierie & Data",
      title: data.title,
      reason: data.reason,
      locations: data.locations,
      headcount: data.headcount,
      target_date: data.target_date ?? null,
      missions: data.missions,
      must_have_skills: data.must_have_skills,
      learnable_skills: data.learnable_skills,
      proposed_criteria: data.proposed_criteria,
      status: data.submit ? "SUBMITTED" : "DRAFT",
      drh_comment: null,
      offer_id: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    mockDb.requests.unshift(created);
    pushAudit(user, created.status === "SUBMITTED" ? "REQUEST_SUBMITTED" : "REQUEST_CREATED", "recruitment_request", created.id);
    if (created.status === "SUBMITTED") {
      pushNotif("REQUEST_SUBMITTED", "Nouvelle demande à examiner", `${user.full_name} a soumis « ${created.title} ».`, "request", created.id);
    }
    return created;
  }
  return api.post("/requests", data);
}

export async function updateRequest(id: Id, data: RequestPatch): Promise<RecruitmentRequest> {
  if (USE_MOCKS) {
    await delay(180);
    const req = mockDb.requests.find((r) => r.id === id);
    if (!req) throw new ApiError(404, "Demande introuvable");
    const user = getActiveMockUser();
    Object.assign(req, {
      ...data,
      status: data.submit ? "SUBMITTED" : req.status,
      updated_at: new Date().toISOString(),
    });
    pushAudit(user, data.submit ? "REQUEST_RESUBMITTED" : "REQUEST_UPDATED", "recruitment_request", req.id);
    return { ...req };
  }
  return api.patch(`/requests/${id}`, data);
}

export async function reviewRequest(
  id: Id,
  decision: ReviewDecision,
  comment?: string,
  recruiter_id?: Id
): Promise<RecruitmentRequest> {
  if (USE_MOCKS) {
    await delay(220);
    const req = mockDb.requests.find((r) => r.id === id);
    if (!req) throw new ApiError(404, "Demande introuvable");
    if (decision !== "APPROVED" && !comment?.trim()) {
      throw new ApiError(422, "Un motif est obligatoire pour demander des précisions ou refuser.");
    }
    const user = getActiveMockUser();
    req.status = decision;
    req.drh_comment = comment ?? null;
    req.updated_at = new Date().toISOString();

    if (decision === "APPROVED") {
      const offerId = nextId("off");
      const versionId = nextId("v");
      const nowIso = new Date().toISOString();
      mockDb.offers.unshift({
        id: offerId,
        request_id: req.id,
        recruiter_id: recruiter_id ?? "u-recruiter",
        department: req.department,
        status: "DRAFT",
        current_version: {
          id: versionId,
          offer_id: offerId,
          version_number: "v1.0",
          title: req.title,
          description: req.missions,
          locations: req.locations,
          qualifications: req.must_have_skills.join(", "),
          conditions: "CDI — À compléter par le recruteur",
          is_frozen: true,
          created_by: user.id,
          created_at: nowIso,
        },
        versions: [
          {
            id: versionId,
            offer_id: offerId,
            version_number: "v1.0",
            title: req.title,
            description: req.missions,
            locations: req.locations,
            qualifications: req.must_have_skills.join(", "),
            conditions: "CDI — À compléter par le recruteur",
            is_frozen: true,
            created_by: user.id,
            created_at: nowIso,
          },
        ],
        strategy_channels: [],
        strategy_notes: null,
        strategy_status: null,
        strategy_validated_by: null,
        strategy_drh_comment: null,
        grid_validated_by: user.id,
        grid_frozen_at: nowIso,
        closed_by: null,
        closed_at: null,
        created_at: nowIso,
        criteria: req.proposed_criteria.map((c, idx) => ({
          id: `${offerId}-c${idx + 1}`,
          label: c.label,
          category: c.category,
          weight: c.weight,
          max_score: c.max_score ?? 20,
        })),
      });
      req.offer_id = offerId;
      pushNotif("OFFER_CREATED", "Nouvelle offre créée", `La demande « ${req.title} » a été approuvée et la grille v1.0 figée.`, "job_offer", offerId);
    } else if (decision === "NEEDS_CLARIFICATION") {
      pushNotif("REQUEST_CLARIFICATION", "Précisions demandées (≠ refusée)", comment ?? req.title, "request", req.id);
    }
    pushAudit(user, `REQUEST_${decision}`, "recruitment_request", req.id, { reason: comment ?? null, offer_id: req.offer_id ?? null });
    return { ...req };
  }
  return api.post(`/requests/${id}/review`, { decision, comment, recruiter_id });
}
