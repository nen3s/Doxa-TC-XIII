import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import type { FinalVote } from "./enums";
import type {
  Application,
  CandidateRankingItem,
  FinalDecisionOut,
  Id,
  JobOffer,
  Page,
  RankingOut,
} from "./types";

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

export interface Finalist extends CandidateRankingItem {
  offer_title: string;
}

/** Candidatures transmises par le recruteur, dans le périmètre du manager. */
export async function listFinalists(): Promise<Finalist[]> {
  if (isMockMode()) {
    return mockRankingStore.candidates.map((c) => ({
      ...c,
      offer_title: "Analyste Données Bancaires",
    }));
  }
  const [applications, offers] = await Promise.all([
    api.get<Page<Application>>(withQuery("/applications", { size: 100 })),
    api.get<Page<JobOffer>>(withQuery("/offers", { size: 100 })),
  ]);
  const transmitted = applications.items.filter((a) => a.transmitted_at);
  const offerIds = [...new Set(transmitted.map((a) => a.offer_id))];
  const rankings = await Promise.all(offerIds.map(getRanking));
  return rankings.flatMap((ranking) =>
    ranking.candidates
      .filter((c) => transmitted.some((a) => a.id === c.application_id))
      .map((c) => ({
        ...c,
        offer_title:
          offers.items.find((o) => o.id === ranking.offer_id)?.current_version?.title ?? "Offre",
      })),
  );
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
              [tokenStore.get() === "mock:MANAGER" ? "manager_vote" : "drh_vote"]: vote,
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
