// Shared enums aligned with PRD_BACKEND §2 & origin/backend
export type Role =
  | "MANAGER"
  | "DRH"
  | "RECRUITER"
  | "INTERNAL_EVALUATOR"
  | "OPERATIONAL_EVALUATOR"
  | "CANDIDATE";

export type RequestReason = "DEPARTURE" | "CREATION" | "WORKLOAD";

export type RequestStatus =
  | "DRAFT"
  | "SUBMITTED"
  | "NEEDS_CLARIFICATION"
  | "APPROVED"
  | "REFUSED";

export type OfferStatus = "DRAFT" | "STRATEGY_PENDING" | "OPEN" | "CLOSED";

export type StrategyStatus = "PROPOSED" | "APPROVED" | "REJECTED";

export type SearchChannel = "INTERNAL" | "JOBBOARD" | "NETWORK" | "AGENCY";

export type CriterionCategory = "TECH" | "REASONING" | "SOFT" | "MUST_HAVE";

export type ApplicationStatus =
  | "RECEIVED"
  | "PRESELECTED"
  | "REJECTED"
  | "INTERVIEW_SCHEDULED"
  | "EVALUATED"
  | "COMPLEMENT_REQUESTED"
  | "FINAL_SELECTED"
  | "FINAL_NOT_SELECTED";

export type InterviewStatus =
  | "PROPOSED"
  | "CONFIRMED"
  | "RESCHEDULE_REQUESTED"
  | "CANCELLED_EVALUATOR"
  | "RESCHEDULED"
  | "COMPLETED";

export type InterviewType = "HR" | "TECHNICAL" | "PRACTICAL_TEST" | "MANAGER";

export type Recommendation = "STRONG_YES" | "YES" | "MAYBE" | "NO";

export type ManagerStance = "FAVORABLE" | "NEUTRAL" | "UNFAVORABLE";

export type FinalVote = "PENDING" | "APPROVE" | "REJECT" | "REQUEST_COMPLEMENT";

export type FinalOutcome = "PENDING" | "SELECTED" | "NOT_SELECTED" | "COMPLEMENT";

export type DocType = "CV" | "COVER_LETTER" | "DIPLOMA" | "OTHER";

export type CandidateStatus = "RECEIVED" | "IN_PROGRESS" | "SELECTED" | "NOT_RETAINED";

export const ROLE_LABELS: Record<Role, string> = {
  MANAGER: "Responsable de structure",
  DRH: "DRH",
  RECRUITER: "Recruteur interne",
  INTERNAL_EVALUATOR: "Évaluateur interne",
  OPERATIONAL_EVALUATOR: "Évaluateur opérationnel",
  CANDIDATE: "Candidat",
};

export const ROLE_SHORT_LABELS: Record<Role, string> = {
  MANAGER: "Manager",
  DRH: "DRH",
  RECRUITER: "Recruteur",
  INTERNAL_EVALUATOR: "Coordinateur",
  OPERATIONAL_EVALUATOR: "Évaluateur",
  CANDIDATE: "Candidat",
};

export const INTERVIEW_TYPE_LABELS: Record<InterviewType, string> = {
  HR: "Entretien RH",
  TECHNICAL: "Entretien technique",
  PRACTICAL_TEST: "Test pratique",
  MANAGER: "Entretien Manager",
};

export const REASON_LABELS: Record<RequestReason, string> = {
  DEPARTURE: "Départ / Remplacement",
  CREATION: "Création de poste",
  WORKLOAD: "Hausse d'activité",
};

export const CHANNEL_LABELS: Record<SearchChannel, string> = {
  INTERNAL: "Mobilité interne",
  JOBBOARD: "Plateformes d'emploi",
  NETWORK: "Réseaux professionnels",
  AGENCY: "Cabinet spécialisé",
};

export const CATEGORY_LABELS: Record<CriterionCategory, string> = {
  TECH: "Technique",
  REASONING: "Raisonnement",
  SOFT: "Savoir-être",
  MUST_HAVE: "Indispensable",
};

export const RECOMMENDATION_LABELS: Record<Recommendation, string> = {
  STRONG_YES: "Fortement recommandé",
  YES: "Favorable",
  MAYBE: "Réservé",
  NO: "Défavorable",
};
