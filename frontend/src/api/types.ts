// Domain models aligned with origin/backend (eb57b3f) & origin/ia-b (5b02612)
import type {
  ApplicationStatus,
  CandidateStatus,
  CriterionCategory,
  DocType,
  FinalOutcome,
  FinalVote,
  InterviewStatus,
  InterviewType,
  ManagerStance,
  OfferStatus,
  Recommendation,
  RequestReason,
  RequestStatus,
  Role,
  SearchChannel,
  StrategyStatus,
} from "./enums";

export type Id = string;

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

export interface User {
  id: Id;
  email: string;
  full_name: string;
  role: Role;
  department?: string | null;
  department_id?: string | null;
  title?: string | null;
  skills: string[];
}

export interface Token {
  access_token: string;
  user: User;
}

export interface CriterionInput {
  label: string;
  category: CriterionCategory;
  weight: number;
  max_score?: number;
}

export interface Criterion extends CriterionInput {
  id: Id;
  max_score: number;
}

export interface RecruitmentRequest {
  id: Id;
  requester_id: Id;
  requester_name?: string;
  department: string;
  department_id?: string | null;
  title: string;
  reason: RequestReason;
  replaced_person?: string | null;
  workload_context?: string | null;
  locations: string[];
  headcount: number;
  target_date: string | null;
  missions: string;
  must_have_skills: string[];
  learnable_skills: string[];
  proposed_criteria: CriterionInput[];
  status: RequestStatus;
  drh_comment: string | null;
  offer_id?: Id | null;
  created_at: string;
  updated_at: string;
}

export interface NewRequest {
  department?: string;
  title: string;
  reason: RequestReason;
  locations: string[];
  headcount: number;
  target_date?: string | null;
  missions: string;
  must_have_skills: string[];
  learnable_skills: string[];
  proposed_criteria: CriterionInput[];
  submit?: boolean;
}

export type RequestPatch = Partial<Omit<NewRequest, "department">>;

export interface OfferVersion {
  id: Id;
  offer_id: Id;
  version_number: string;
  title: string;
  description: string;
  locations: string[];
  qualifications: string;
  conditions: string;
  is_frozen: boolean;
  created_by: Id;
  created_at: string;
}

export interface JobOffer {
  id: Id;
  request_id: Id;
  recruiter_id: Id;
  department?: string;
  status: OfferStatus;
  current_version: OfferVersion | null;
  strategy_channels: SearchChannel[];
  strategy_status: StrategyStatus | null;
  grid_validated_by: Id | null;
  grid_frozen_at: string | null;
  closed_by: Id | null;
  closed_at: string | null;
  created_at: string;
  counts?: {
    received: number;
    preselected: number;
    interview_scheduled: number;
    evaluated: number;
    rejected: number;
  };
  has_alert?: boolean;
}

export interface JobOfferDetail extends JobOffer {
  versions: OfferVersion[];
  strategy_notes: string | null;
  strategy_validated_by: Id | null;
  strategy_drh_comment: string | null;
  criteria: Criterion[];
}

export interface Grid {
  offer_id: Id;
  is_frozen: boolean;
  grid_validated_by: Id | null;
  grid_frozen_at: string | null;
  criteria: Criterion[];
}

export interface Strategy {
  offer_id: Id;
  channels: SearchChannel[];
  notes: string | null;
  status: StrategyStatus;
  validated_by: Id | null;
  drh_comment: string | null;
}

export interface CandidateInfo {
  id: Id;
  full_name: string;
  email: string;
  phone?: string | null;
}

export interface DocumentItem {
  id: Id;
  application_id: Id;
  doc_type: DocType;
  filename: string | null;
  mime_type: string | null;
  extracted_text?: string | null;
  is_purged?: boolean;
  uploaded_at: string;
}

export interface Application {
  id: Id;
  offer_id: Id;
  offer_title?: string;
  candidate: CandidateInfo;
  status: ApplicationStatus;
  preselection_reason?: string | null;
  manager_opinion?: string | null;
  manager_stance?: ManagerStance | null;
  manager_opinion_requested?: boolean;
  created_at: string;
  evaluated_at: string | null;
  retention_expires_at: string | null;
  transmitted_at: string | null;
  final_outcome: FinalOutcome | null;
  is_purged?: boolean;
  other_offer_count?: number;
}

export interface ApplicationDetail extends Application {
  documents: DocumentItem[];
  interviews: Interview[];
  evaluations: Evaluation[];
  final_decision?: FinalDecision | null;
}

export interface Slot {
  slot_id: string;
  start_at: string;
  end_at: string;
}

export interface InterviewAssignment {
  evaluator_id: Id;
  evaluator_name?: string;
  assigned_skills: string[];
  status: "ASSIGNED" | "DECLINED" | "DRAFT" | "SUBMITTED" | "COMPLETED";
}

export interface Interview {
  id: Id;
  application_id: Id;
  offer_id?: Id;
  offer_title?: string;
  candidate_name?: string;
  offer_version_id: Id;
  interview_type: InterviewType;
  status: InterviewStatus;
  start_at: string | null;
  end_at: string | null;
  proposed_slots: Slot[];
  candidate_constraint_text: string | null;
  location_or_link: string;
  candidate_instructions: string;
  rescheduled_from_id: Id | null;
  evaluators: InterviewAssignment[];
}

export interface SuggestedQuestion {
  question: string;
  skill?: string;
  what_to_look_for?: string;
}

export interface ScoreItem {
  criterion_id: Id;
  score: number;
  comment?: string | null;
}

export interface Evaluation {
  id: Id;
  interview_id: Id;
  evaluator_id: Id;
  evaluator_name?: string;
  offer_version_id: Id;
  assigned_skills: string[];
  status: "ASSIGNED" | "DRAFT" | "SUBMITTED" | "DECLINED";
  ai_suggested_questions: SuggestedQuestion[];
  overall_comment: string | null;
  recommendation: Recommendation | null;
  submitted_at: string | null;
  scores: ScoreItem[];
}

export interface RankedEvaluation {
  evaluator_name: string;
  score: number;
  recommendation: Recommendation;
  overall_comment: string;
}

export interface RankedCandidate {
  application_id: Id;
  candidate_name: string;
  status: ApplicationStatus;
  official_score: number;
  score_spread: number;
  has_divergence: boolean;
  divergence_reasons: string[];
  evaluations: RankedEvaluation[];
  manager_vote: FinalVote;
  drh_vote: FinalVote;
  manager_comment?: string | null;
  drh_comment?: string | null;
  final_outcome?: FinalOutcome;
}

export interface Ranking {
  offer_id: Id;
  candidates: RankedCandidate[];
}

export interface FinalDecision {
  application_id: Id;
  drh_vote: FinalVote;
  drh_comment: string | null;
  drh_voted_at: string | null;
  manager_vote: FinalVote;
  manager_comment: string | null;
  manager_voted_at: string | null;
  final_outcome: FinalOutcome;
  decision_recorded_by: Id | null;
  decision_recorded_at: string | null;
}

export interface AuditLog {
  id: Id;
  actor_id: Id;
  actor_name?: string;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: Id;
  offer_id: Id | null;
  application_id: Id | null;
  offer_version: string | null;
  reason: string | null;
  meta?: Record<string, unknown>;
  created_at: string;
}

export interface Notification {
  id: Id;
  type: string;
  title: string;
  body: string;
  entity_type: string;
  entity_id: Id;
  is_read: boolean;
  created_at: string;
}

export interface CandidateInterviewOut {
  id: Id;
  interview_type: InterviewType;
  location_or_link: string;
  candidate_instructions: string;
  status: InterviewStatus;
  start_at: string | null;
  end_at: string | null;
  proposed_slots: Slot[];
  replaces_previous?: boolean;
}

export interface CandidateApplicationOut {
  application_id: Id;
  offer_title: string;
  status: CandidateStatus;
  interviews: CandidateInterviewOut[];
  documents: DocumentItem[];
}

export interface CandidateSpaceOut {
  full_name: string;
  applications: CandidateApplicationOut[];
}

export interface AICitation {
  document_id: string;
  application_id: string;
  candidate_name?: string;
  filename: string;
  section: string;
  page?: number;
  excerpt: string;
  warning?: string | null;
}

export interface AIProposedAction {
  action_id: string;
  type: "RESCHEDULE_INTERVIEWS" | "CREATE_SCHEDULE" | "DRAFT_REQUEST" | "DRAFT_OFFER" | string;
  summary: string;
  diff_rows?: Array<{ label: string; before: string; after: string }>;
  payload: Record<string, unknown>;
  requires_confirmation: boolean;
}

export interface AIResponse {
  session_id: string;
  message: string;
  citations?: AICitation[];
  proposed_action?: AIProposedAction;
}

export interface AIDraftNeedResult {
  missions: string;
  must_have_skills: string[];
  learnable_skills: string[];
  suggested_criteria: CriterionInput[];
}

export interface AIDivergenceSummary {
  consensus_points: string[];
  divergence_points: string[];
  verification_points: string[];
  summary_text: string;
}
