// Aligned with origin/backend: final outcome is recorded automatically when DRH & Manager agree.
import { api, ApiError, USE_MOCKS } from "./client";
import type { FinalVote } from "./enums";
import { computeMockRanking, delay, getActiveMockUser, mockDb, pushAudit, pushNotif } from "./mockStore";
import type { FinalDecision, Id, Ranking } from "./types";

export async function getRanking(offerId: Id): Promise<Ranking> {
  if (USE_MOCKS) {
    await delay(160);
    return { offer_id: offerId, candidates: computeMockRanking(offerId) };
  }
  return api.get(`/offers/${offerId}/ranking`);
}

export async function voteFinalDecision(
  applicationId: Id,
  vote: Exclude<FinalVote, "PENDING">,
  comment: string
): Promise<FinalDecision> {
  if (USE_MOCKS) {
    await delay(220);
    const app = mockDb.applications.find((a) => a.id === applicationId);
    if (!app) throw new ApiError(404, "Candidature introuvable");
    if (!comment.trim()) throw new ApiError(422, "Un commentaire est obligatoire.");
    const user = getActiveMockUser();
    const nowIso = new Date().toISOString();
    const existing: FinalDecision = mockDb.decisions[applicationId] ?? {
      application_id: applicationId,
      drh_vote: "PENDING",
      drh_comment: null,
      drh_voted_at: null,
      manager_vote: "PENDING",
      manager_comment: null,
      manager_voted_at: null,
      final_outcome: "PENDING",
      decision_recorded_by: null,
      decision_recorded_at: null,
    };

    if (vote === "REQUEST_COMPLEMENT") {
      existing.drh_vote = "PENDING";
      existing.manager_vote = "PENDING";
      existing.final_outcome = "COMPLEMENT";
      if (user.role === "DRH") {
        existing.drh_comment = comment;
        existing.drh_voted_at = nowIso;
      } else {
        existing.manager_comment = comment;
        existing.manager_voted_at = nowIso;
      }
      app.status = "COMPLEMENT_REQUESTED";
      app.final_outcome = "COMPLEMENT";
      pushNotif("COMPLEMENT_REQUESTED", "Complément d'évaluation demandé", `${app.candidate.full_name} : ${comment}`, "application", app.id);
    } else {
      if (user.role === "DRH") {
        existing.drh_vote = vote;
        existing.drh_comment = comment;
        existing.drh_voted_at = nowIso;
      } else {
        existing.manager_vote = vote;
        existing.manager_comment = comment;
        existing.manager_voted_at = nowIso;
      }
      if (existing.drh_vote === "APPROVE" && existing.manager_vote === "APPROVE") {
        existing.final_outcome = "SELECTED";
        existing.decision_recorded_by = user.id;
        existing.decision_recorded_at = nowIso;
        app.status = "FINAL_SELECTED";
        app.final_outcome = "SELECTED";
      } else if (existing.drh_vote === "REJECT" && existing.manager_vote === "REJECT") {
        existing.final_outcome = "NOT_SELECTED";
        existing.decision_recorded_by = user.id;
        existing.decision_recorded_at = nowIso;
        app.status = "FINAL_NOT_SELECTED";
        app.final_outcome = "NOT_SELECTED";
      } else {
        existing.final_outcome = "PENDING";
        app.final_outcome = "PENDING";
      }
    }
    mockDb.decisions[applicationId] = existing;
    pushAudit(user, `FINAL_VOTE_${vote}`, "application", applicationId, {
      offer_id: app.offer_id,
      application_id: applicationId,
      reason: comment,
    });
    return { ...existing };
  }
  return api.post(`/applications/${applicationId}/final-decision/vote`, { vote, comment });
}
