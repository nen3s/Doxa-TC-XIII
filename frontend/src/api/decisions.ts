import { api, USE_MOCKS } from "./client";
import type { FinalVote } from "./enums";
import { mockRanking } from "./mocks";
import type { Application, FinalDecision, Id, ManagerStance, Ranking } from "./types";

const mockDecision: FinalDecision = {
  application_id: "a1", drh_vote: "PENDING", drh_comment: null, drh_voted_at: null,
  manager_vote: "PENDING", manager_comment: null, manager_voted_at: null,
  final_outcome: "PENDING", record_comment: null, recorded_by: null, recorded_at: null,
};

export async function getRanking(offerId: Id): Promise<Ranking> {
  if (USE_MOCKS) return mockRanking;
  return api.get(`/offers/${offerId}/ranking`);
}

export async function sendManagerOpinion(applicationId: Id, stance: ManagerStance, opinion: string): Promise<Application | void> {
  if (USE_MOCKS) return;
  return api.post(`/applications/${applicationId}/manager-opinion`, { stance, opinion });
}

export async function voteFinalDecision(
  applicationId: Id,
  vote: Exclude<FinalVote, "PENDING">,
  comment: string,
): Promise<FinalDecision> {
  if (USE_MOCKS) return mockDecision;
  return api.post(`/applications/${applicationId}/final-decision/vote`, { vote, comment });
}

// Records the outcome after the votes
export async function recordFinalDecision(
  applicationId: Id,
  outcome: "SELECTED" | "NOT_SELECTED",
  comment: string,
): Promise<FinalDecision> {
  if (USE_MOCKS) return { ...mockDecision, final_outcome: outcome, record_comment: comment };
  return api.post(`/applications/${applicationId}/final-decision/record`, { outcome, comment });
}
