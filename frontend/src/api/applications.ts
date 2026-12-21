import { api, ApiError, USE_MOCKS, withQuery } from "./client";
import type { ApplicationStatus, ManagerStance } from "./enums";
import { delay, getActiveMockUser, mockDb, pushAudit, pushNotif } from "./mockStore";
import type { Application, ApplicationDetail, DocumentItem, Id, Page } from "./types";

export interface ApplicationFilters {
  offer_id?: Id;
  status?: ApplicationStatus;
  q?: string;
  sort?: "created_at" | "status";
  order?: "asc" | "desc";
  page?: number;
  size?: number;
}

export async function listApplications(filters: ApplicationFilters = {}): Promise<Page<Application>> {
  if (USE_MOCKS) {
    await delay(160);
    const user = getActiveMockUser();
    let items = mockDb.applications.filter((a) => !a.is_purged);
    if (filters.offer_id) {
      const offer = mockDb.offers.find((o) => o.id === filters.offer_id);
      if (offer && user.role === "OPERATIONAL_EVALUATOR" && offer.status === "CLOSED") {
        throw new ApiError(403, "Cette offre a été clôturée par le recruteur. Votre accès aux CV est révoqué.", "OFFER_CLOSED_ACCESS_REVOKED");
      }
      items = items.filter((a) => a.offer_id === filters.offer_id);
    }
    if (user.role === "OPERATIONAL_EVALUATOR") {
      items = items.filter((a) => {
        const offer = mockDb.offers.find((o) => o.id === a.offer_id);
        if (offer?.status === "CLOSED") return false;
        const ivs = mockDb.interviews.filter((iv) => iv.application_id === a.id);
        return ivs.some((iv) => iv.evaluators.some((e) => e.evaluator_id === user.id));
      });
    }
    if (user.role === "MANAGER") {
      items = items.filter((a) => a.status !== "RECEIVED");
    }
    if (filters.status) items = items.filter((a) => a.status === filters.status);
    if (filters.q) {
      const q = filters.q.toLowerCase();
      items = items.filter(
        (a) =>
          a.candidate.full_name.toLowerCase().includes(q) ||
          a.candidate.email.toLowerCase().includes(q)
      );
    }
    const page = filters.page ?? 1;
    const size = filters.size ?? 20;
    const start = (page - 1) * size;
    return { items: items.slice(start, start + size), total: items.length, page, size };
  }
  const { offer_id, ...rest } = filters;
  const path = offer_id ? `/offers/${offer_id}/applications` : "/applications";
  return api.get(withQuery(path, { ...rest }));
}

export async function getApplication(id: Id): Promise<ApplicationDetail> {
  if (USE_MOCKS) {
    await delay(140);
    const app = mockDb.applications.find((a) => a.id === id);
    if (!app) throw new ApiError(404, "Candidature introuvable");
    if (app.is_purged) {
      throw new ApiError(410, "Cette candidature a expiré et a été purgée (rétention légale 1 an dépassée).", "RESOURCE_PURGED");
    }
    const offer = mockDb.offers.find((o) => o.id === app.offer_id);
    const user = getActiveMockUser();
    if (user.role === "OPERATIONAL_EVALUATOR" && offer?.status === "CLOSED") {
      throw new ApiError(403, "Cette offre a été clôturée par le recruteur. Votre accès aux CV est révoqué.", "OFFER_CLOSED_ACCESS_REVOKED");
    }
    const documents = mockDb.documents.filter((d) => d.application_id === app.id && !d.is_purged);
    const interviews = mockDb.interviews.filter((iv) => iv.application_id === app.id);
    const evaluations = mockDb.evaluations.filter((ev) => interviews.some((iv) => iv.id === ev.interview_id));
    return {
      ...app,
      documents,
      interviews,
      evaluations:
        user.role === "OPERATIONAL_EVALUATOR"
          ? evaluations.filter((e) => e.evaluator_id === user.id)
          : evaluations,
      final_decision: mockDb.decisions[app.id] ?? null,
    };
  }
  return api.get(`/applications/${id}`);
}

export async function preselectApplication(
  id: Id,
  decision: "PRESELECTED" | "REJECTED",
  reason: string,
  ask_manager = false
): Promise<Application> {
  if (USE_MOCKS) {
    await delay(200);
    const app = mockDb.applications.find((a) => a.id === id);
    if (!app) throw new ApiError(404, "Candidature introuvable");
    if (decision === "REJECTED" && !reason.trim()) {
      throw new ApiError(422, "Un motif est obligatoire pour écarter un candidat.");
    }
    const user = getActiveMockUser();
    app.status = decision;
    app.preselection_reason = reason;
    if (ask_manager) {
      app.manager_opinion_requested = true;
      pushNotif("MANAGER_OPINION_REQUESTED", "Avis Manager sollicité", `Inès demande votre avis sur ${app.candidate.full_name}.`, "application", app.id);
    }
    pushAudit(user, `APPLICATION_${decision}`, "application", app.id, {
      offer_id: app.offer_id,
      application_id: app.id,
      reason,
    });
    return { ...app };
  }
  return api.post(`/applications/${id}/preselect`, { decision, reason, ask_manager });
}

export async function sendManagerOpinion(
  id: Id,
  stance: ManagerStance,
  opinion: string
): Promise<Application> {
  if (USE_MOCKS) {
    await delay(180);
    const app = mockDb.applications.find((a) => a.id === id);
    if (!app) throw new ApiError(404, "Candidature introuvable");
    const user = getActiveMockUser();
    app.manager_stance = stance;
    app.manager_opinion = opinion;
    app.manager_opinion_requested = false;
    pushAudit(user, "MANAGER_OPINION_SENT", "application", app.id, {
      offer_id: app.offer_id,
      application_id: app.id,
      reason: opinion,
    });
    return { ...app };
  }
  return api.post(`/applications/${id}/manager-opinion`, { stance, opinion });
}

export async function transmitToDrh(id: Id): Promise<Application> {
  if (USE_MOCKS) {
    await delay(200);
    const app = mockDb.applications.find((a) => a.id === id);
    if (!app) throw new ApiError(404, "Candidature introuvable");
    const user = getActiveMockUser();
    app.transmitted_at = new Date().toISOString();
    pushNotif("TRANSMITTED_TO_DRH", "Dossier transmis à la DRH", `Le dossier de ${app.candidate.full_name} est prêt pour décision finale.`, "application", app.id);
    pushAudit(user, "APPLICATION_TRANSMITTED_TO_DRH", "application", app.id, {
      offer_id: app.offer_id,
      application_id: app.id,
    });
    return { ...app };
  }
  return api.post(`/applications/${id}/transmit-to-drh`);
}

export async function getDocumentText(documentId: Id): Promise<{ document_id: Id; extracted_text: string }> {
  if (USE_MOCKS) {
    await delay(100);
    const doc = mockDb.documents.find((d) => d.id === documentId);
    if (!doc) throw new ApiError(404, "Document introuvable");
    if (doc.is_purged) throw new ApiError(410, "Document purgé (rétention 1 an dépassée).");
    return { document_id: doc.id, extracted_text: doc.extracted_text ?? "" };
  }
  return api.get(`/documents/${documentId}/text`);
}

export type { DocumentItem };
