// Aligned with origin/backend: saving uses PUT /interviews/{id}/evaluation (singular).
// Reading ai_suggested_questions uses GET /applications/{id}/evaluations.
import { api, ApiError, USE_MOCKS } from "./client";
import type { Recommendation } from "./enums";
import { delay, getActiveMockUser, mockDb, nextId, pushAudit } from "./mockStore";
import type { Evaluation, Id, ScoreItem } from "./types";

export interface SaveEvaluationInput {
  scores: ScoreItem[];
  overall_comment?: string;
  recommendation?: Recommendation;
  submit: boolean;
}

export async function listApplicationEvaluations(applicationId: Id): Promise<Evaluation[]> {
  if (USE_MOCKS) {
    await delay(120);
    const user = getActiveMockUser();
    const ivs = mockDb.interviews.filter((iv) => iv.application_id === applicationId);
    const evals = mockDb.evaluations.filter((ev) => ivs.some((iv) => iv.id === ev.interview_id));
    if (user.role === "OPERATIONAL_EVALUATOR") {
      return evals.filter((ev) => ev.evaluator_id === user.id);
    }
    return evals;
  }
  return api.get(`/applications/${applicationId}/evaluations`);
}

export async function saveEvaluation(interviewId: Id, data: SaveEvaluationInput): Promise<Evaluation> {
  if (USE_MOCKS) {
    await delay(220);
    const user = getActiveMockUser();
    const iv = mockDb.interviews.find((i) => i.id === interviewId);
    if (!iv) throw new ApiError(404, "Entretien introuvable");
    const offer = mockDb.offers.find((o) => o.id === iv.offer_id);
    if (offer?.status === "CLOSED") {
      throw new ApiError(403, "Offre clôturée par le recruteur. Accès révoqué.", "OFFER_CLOSED_ACCESS_REVOKED");
    }
    let ev = mockDb.evaluations.find((e) => e.interview_id === interviewId && e.evaluator_id === user.id);
    if (!ev) {
      ev = {
        id: nextId("ev"),
        interview_id: interviewId,
        evaluator_id: user.id,
        evaluator_name: user.full_name,
        offer_version_id: iv.offer_version_id,
        assigned_skills: [],
        status: "DRAFT",
        ai_suggested_questions: [],
        overall_comment: null,
        recommendation: null,
        submitted_at: null,
        scores: [],
      };
      mockDb.evaluations.push(ev);
    }
    ev.scores = data.scores;
    ev.overall_comment = data.overall_comment ?? null;
    ev.recommendation = data.recommendation ?? null;
    ev.status = data.submit ? "SUBMITTED" : "DRAFT";
    if (data.submit) {
      ev.submitted_at = new Date().toISOString();
      iv.status = "COMPLETED";
      const assign = iv.evaluators.find((e) => e.evaluator_id === user.id);
      if (assign) assign.status = "COMPLETED";
      const app = mockDb.applications.find((a) => a.id === iv.application_id);
      if (app) {
        app.status = "EVALUATED";
        app.evaluated_at = ev.submitted_at;
        const exp = new Date();
        exp.setDate(exp.getDate() + 365);
        app.retention_expires_at = exp.toISOString();
      }
    }
    pushAudit(user, data.submit ? "EVALUATION_SUBMITTED" : "EVALUATION_DRAFT_SAVED", "evaluation", ev.id, {
      offer_id: iv.offer_id ?? null,
      application_id: iv.application_id,
    });
    return { ...ev };
  }
  return api.put(`/interviews/${interviewId}/evaluation`, data);
}
