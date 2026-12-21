import { api, tokenStore, USE_MOCKS } from "./client";
import type { Recommendation } from "./enums";
import type { EvaluationOut, Id } from "./types";

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

let mockEvaluationsStore: EvaluationOut[] = [
  {
    id: "eval-1",
    interview_id: "int-1",
    evaluator_id: "mock-operational_evaluator",
    assigned_skills: ["Power BI", "SQL"],
    ai_suggested_questions: [
      {
        skill: "Power BI",
        question: "Comment avez-vous modélisé les indicateurs de risque crédit dans Power BI (DAX / modèle en étoile) ?",
        what_to_observe: "Capacité à distinguer un vrai projet bancaire d'une simple formation.",
      },
      {
        skill: "SQL",
        question: "Comment optimisez-vous une requête SQL lente sur plusieurs millions de lignes ?",
        what_to_observe: "Connaissance des index, plans d'exécution et agrégations.",
      },
    ],
    overall_comment: null,
    recommendation: null,
    scores: [],
    submitted_at: null,
  },
];

export async function listApplicationEvaluations(applicationId: Id): Promise<EvaluationOut[]> {
  if (isMockMode()) return mockEvaluationsStore;
  return api.get<EvaluationOut[]>(`/applications/${applicationId}/evaluations`);
}

export async function upsertEvaluation(
  interviewId: Id,
  payload: {
    overall_comment: string;
    recommendation: Recommendation;
    scores: Array<{ criterion_id: Id; score: number; comment?: string }>;
  },
): Promise<EvaluationOut> {
  if (isMockMode()) {
    const updated: EvaluationOut = {
      ...mockEvaluationsStore[0],
      interview_id: interviewId,
      overall_comment: payload.overall_comment,
      recommendation: payload.recommendation,
      scores: payload.scores.map((s) => ({
        criterion_id: s.criterion_id,
        score: s.score,
        comment: s.comment ?? null,
      })),
      submitted_at: new Date().toISOString(),
    };
    mockEvaluationsStore = [updated];
    return updated;
  }
  return api.put<EvaluationOut>(`/interviews/${interviewId}/evaluation`, payload);
}
