import { api, tokenStore, USE_MOCKS } from "./client";
import type { Recommendation } from "./enums";
import type {
  ApplicationDetail,
  CriterionOut,
  EvaluationOut,
  Id,
  Interview,
  JobOffer,
} from "./types";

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
        rationale: "Capacité à distinguer un vrai projet bancaire d'une simple formation.",
      },
      {
        skill: "SQL",
        question: "Comment optimisez-vous une requête SQL lente sur plusieurs millions de lignes ?",
        rationale: "Connaissance des index, plans d'exécution et agrégations.",
      },
    ],
    overall_comment: null,
    recommendation: null,
    scores: [],
    submitted_at: null,
  },
];

export interface EvaluationDossier {
  version: string;
  qualifications: string;
  cvText: string;
  criteria: CriterionOut[];
  evaluation?: EvaluationOut;
}

/** Tout ce qu'il faut pour noter un entretien : CV, exigences, grille figée et ma saisie en cours. */
export async function getEvaluationDossier(interview: Interview): Promise<EvaluationDossier> {
  if (isMockMode()) {
    return {
      version: "v1.0",
      qualifications: "Power BI, SQL, secteur bancaire.",
      cvText:
        "2023–2025 : Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power BI de suivi du risque crédit et requêtage SQL avancé.",
      criteria: [
        { id: "c1", label: "Power BI & SQL en production", category: "TECH", weight: 60, max_score: 20 },
        { id: "c2", label: "Analyse & diagnostic", category: "REASONING", weight: 40, max_score: 20 },
      ],
      evaluation: mockEvaluationsStore.find((e) => e.interview_id === interview.id),
    };
  }
  const application = await api.get<ApplicationDetail & { evaluations: EvaluationOut[] }>(
    `/applications/${interview.application_id}`,
  );
  const cv = application.documents.find((d) => d.doc_type === "CV");
  const [offer, text] = await Promise.all([
    api.get<JobOffer>(`/offers/${application.offer_id}`),
    cv ? api.get<{ extracted_text: string | null }>(`/documents/${cv.id}/text`) : null,
  ]);
  return {
    version: offer.current_version?.version_number ?? "",
    qualifications: offer.current_version?.qualifications ?? "",
    cvText: text?.extracted_text ?? "",
    criteria: offer.criteria ?? [],
    evaluation: application.evaluations.find((e) => e.interview_id === interview.id),
  };
}

export async function upsertEvaluation(
  interviewId: Id,
  payload: {
    submit: boolean;
    overall_comment: string | null;
    recommendation: Recommendation | null;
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
      status: payload.submit ? "SUBMITTED" : "DRAFT",
      submitted_at: payload.submit ? new Date().toISOString() : null,
    };
    mockEvaluationsStore = [updated];
    return updated;
  }
  return api.put<EvaluationOut>(`/interviews/${interviewId}/evaluation`, payload);
}
