// Shared enums aligned with PRD_BACKEND.md §2 and backend/app/core/enums.py

export type Role =
  | "MANAGER"
  | "DRH"
  | "RECRUITER"
  | "INTERNAL_EVALUATOR"
  | "OPERATIONAL_EVALUATOR"
  | "CANDIDATE";

export type RequestStatus =
  | "DRAFT"
  | "SUBMITTED"
  | "NEEDS_CLARIFICATION"
  | "APPROVED"
  | "REFUSED";

export type RequestReason = "DEPARTURE" | "CREATION" | "WORKLOAD";

export type OfferStatus = "DRAFT" | "STRATEGY_PENDING" | "OPEN" | "CLOSED";

export type SearchChannel = "INTERNAL" | "JOBBOARD" | "NETWORK" | "AGENCY";

export type StrategyStatus = "PROPOSED" | "APPROVED" | "REJECTED";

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

export type FinalVote = "PENDING" | "APPROVE" | "REJECT" | "REQUEST_COMPLEMENT";

export type Recommendation = "STRONG_YES" | "YES" | "MAYBE" | "NO";

export type ManagerStance = "FAVORABLE" | "NEUTRAL" | "RESERVATIONS";

export type DocumentType = "CV" | "COVER_LETTER" | "DIPLOMA" | "OTHER";
