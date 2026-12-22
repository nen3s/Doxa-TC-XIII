import { api, tokenStore, USE_MOCKS } from "./client";
import type { FinalVote } from "./enums";
import type { FinalDecisionOut, Id, RankingOut } from "./types";

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

let mockRankingStore: RankingOut = {
  offer_id: "off-1",
  candidates: [
    {
      application_id: "app-1",
      candidate_name: "Sarah Boudiaf",
      status: "EVALUATED",
      official_score: 17.4,
      score_spread: 1.2,
      has_divergence: false,
      divergence_reasons: [],
      manager_vote: "APPROVE",
      drh_vote: "PENDING",
    },
    {
      application_id: "app-2",
      candidate_name: "Karim Mansouri",
      status: "EVALUATED",
      official_score: 18.0,
      score_spread: 6.5,
      has_divergence: true,
      divergence_reasons: ["Mehdi (Technique): 18/20 vs Manager: Réserves métier"],
      manager_vote: "REJECT",
      drh_vote: "PENDING",
    },
  ],
};

export async function getRanking(offerId: Id): Promise<RankingOut> {
  if (isMockMode()) return mockRankingStore;
  return api.get<RankingOut>(`/offers/${offerId}/ranking`);
}

export async function voteFinalDecision(
  applicationId: Id,
  vote: Exclude<FinalVote, "PENDING">,
  comment: string,
): Promise<FinalDecisionOut> {
  if (isMockMode()) {
    mockRankingStore = {
      ...mockRankingStore,
      candidates: mockRankingStore.candidates.map((c) =>
        c.application_id === applicationId
          ? {
              ...c,
              drh_vote: vote,
              status:
                vote === "REQUEST_COMPLEMENT"
                  ? "COMPLEMENT_REQUESTED"
                  : vote === "APPROVE" && c.manager_vote === "APPROVE"
                    ? "FINAL_SELECTED"
                    : c.status,
            }
          : c,
      ),
    };
    return {
      application_id: applicationId,
      drh_vote: vote,
      drh_comment: comment,
      drh_voted_at: new Date().toISOString(),
      manager_vote: "PENDING",
      manager_comment: null,
      manager_voted_at: null,
      final_outcome: vote === "REQUEST_COMPLEMENT" ? "COMPLEMENT" : "PENDING",
    };
  }
  return api.post<FinalDecisionOut>(`/applications/${applicationId}/final-decision/vote`, {
    vote,
    comment,
  });
}
