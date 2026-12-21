// Copied from PRD_BACKEND §2
export type Role =
  | "MANAGER" | "DRH" | "RECRUITER"
  | "INTERNAL_EVALUATOR" | "OPERATIONAL_EVALUATOR" | "CANDIDATE";

export type RequestStatus =
  | "DRAFT" | "SUBMITTED" | "NEEDS_CLARIFICATION" | "APPROVED" | "REFUSED";

export type OfferStatus = "DRAFT" | "STRATEGY_PENDING" | "OPEN" | "CLOSED";

export type ApplicationStatus =
  | "RECEIVED" | "PRESELECTED" | "REJECTED" | "INTERVIEW_SCHEDULED" | "EVALUATED"
  | "COMPLEMENT_REQUESTED" | "FINAL_SELECTED" | "FINAL_NOT_SELECTED";

export type InterviewStatus =
  | "PROPOSED" | "CONFIRMED" | "RESCHEDULE_REQUESTED"
  | "CANCELLED_EVALUATOR" | "RESCHEDULED" | "COMPLETED";

export type InterviewType = "HR" | "TECHNICAL" | "PRACTICAL_TEST" | "MANAGER";

export type FinalVote = "PENDING" | "APPROVE" | "REJECT" | "REQUEST_COMPLEMENT";
