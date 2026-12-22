import type {
  ApplicationStatus,
  CriterionCategory,
  DocumentType,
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
  department: string | null;
  skills: string[];
  is_active: boolean;
}

export interface TokenOut {
  access_token: string;
  token_type: string;
  user: User;
}

export interface CriterionIn {
  label: string;
  category: CriterionCategory;
  weight: number;
  max_score: number;
}

export interface CriterionOut extends CriterionIn {
  id: Id;
}

export interface RecruitmentRequest {
  id: Id;
  requester_id: Id;
  department: string;
  title: string;
  reason: RequestReason;
  locations: string[];
  headcount: number;
  target_date: string | null;
  missions: string;
  must_have_skills: string[];
  learnable_skills: string[];
  proposed_criteria: CriterionIn[];
  status: RequestStatus;
  drh_comment: string | null;
  created_at: string;
  updated_at: string;
}

export interface NewRequest {
  department?: string | null;
  title: string;
  reason: RequestReason;
  locations: string[];
  headcount: number;
  target_date?: string | null;
  missions: string;
  must_have_skills: string[];
  learnable_skills?: string[];
  proposed_criteria: CriterionIn[];
  submit?: boolean;
}

export interface RequestPatch {
  title?: string;
  reason?: RequestReason;
  locations?: string[];
  headcount?: number;
  target_date?: string | null;
  missions?: string;
  must_have_skills?: string[];
  learnable_skills?: string[];
  proposed_criteria?: CriterionIn[];
  submit?: boolean;
}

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
  status: OfferStatus;
  current_version: OfferVersion | null;
  strategy_channels: SearchChannel[];
  strategy_status: StrategyStatus;
  criteria: CriterionOut[];
  closed_by: Id | null;
  closed_at: string | null;
  created_at: string;
}

export interface JobOfferDetail extends JobOffer {
  versions: OfferVersion[];
  strategy_notes: string | null;
  strategy_drh_comment: string | null;
  grid_validated_by: Id | null;
  grid_frozen_at: string | null;
}

export interface GridOut {
  offer_id: Id;
  is_frozen: boolean;
  grid_validated_by: Id | null;
  grid_frozen_at: string | null;
  criteria: CriterionOut[];
}

export interface CandidateOut {
  id: Id;
  email: string;
  full_name: string;
  phone: string | null;
}

export interface DocumentOut {
  id: Id;
  application_id: Id;
  doc_type: DocumentType;
  filename: string;
  mime_type: string;
  uploaded_at: string;
}

export interface Application {
  id: Id;
  offer_id: Id;
  candidate: CandidateOut;
  status: ApplicationStatus;
  preselection_reason: string | null;
  manager_opinion: string | null;
  manager_stance: ManagerStance | null;
  evaluated_at: string | null;
  retention_expires_at: string | null;
  is_purged: boolean;
  created_at: string;
  transmitted_at?: string | null;
}

export interface ApplicationDetail extends Application {
  documents: DocumentOut[];
  transmitted_to_drh_at: string | null;
  drh_vote: FinalVote;
  drh_comment: string | null;
  manager_vote: FinalVote;
  manager_comment: string | null;
  final_outcome: string;
}

export interface SuggestedQuestion {
  question: string;
  rationale: string;
  skill?: string;
}

export interface InterviewSlot {
  slot_id: Id;
  start_at: string;
  end_at: string;
}

export interface InterviewAssignment {
  evaluator_id: Id;
  assigned_skills: string[];
  status: string;
}

export interface Interview {
  id: Id;
  application_id: Id;
  offer_id?: Id;
  candidate_name?: string;
  offer_title?: string;
  interview_type: InterviewType;
  start_at: string | null;
  end_at: string | null;
  proposed_slots: InterviewSlot[];
  candidate_constraint_text: string | null;
  location_or_link: string | null;
  candidate_instructions: string | null;
  status: InterviewStatus;
  rescheduled_from_id: Id | null;
  evaluators: InterviewAssignment[];
}

export interface EvaluationScoreOut {
  criterion_id: Id;
  score: number;
  comment: string | null;
}

export interface EvaluationOut {
  id: Id;
  interview_id: Id;
  evaluator_id: Id;
  assigned_skills: string[];
  status?: "ASSIGNED" | "DRAFT" | "SUBMITTED";
  ai_suggested_questions: SuggestedQuestion[];
  overall_comment: string | null;
  recommendation: Recommendation | null;
  scores: EvaluationScoreOut[];
  submitted_at: string | null;
}

export interface CandidateRankingItem {
  application_id: Id;
  candidate_name: string;
  status: ApplicationStatus;
  official_score: number | null;
  score_spread: number | null;
  has_divergence: boolean;
  divergence_reasons: string[];
  manager_vote: FinalVote;
  drh_vote: FinalVote;
}

export interface RankingOut {
  offer_id: Id;
  candidates: CandidateRankingItem[];
}

export interface FinalDecisionOut {
  application_id: Id;
  drh_vote: FinalVote;
  drh_comment: string | null;
  drh_voted_at: string | null;
  manager_vote: FinalVote;
  manager_comment: string | null;
  manager_voted_at: string | null;
  final_outcome: string;
}

export interface Notification {
  id: Id;
  type: string;
  title: string;
  body: string;
  entity_type: string | null;
  entity_id: Id | null;
  is_read: boolean;
  created_at: string;
}

export interface AuditLog {
  id: Id;
  actor_id: Id;
  actor_role: Role;
  action: string;
  entity_type: string;
  entity_id: Id;
  offer_id: Id | null;
  application_id: Id | null;
  offer_version: string | null;
  reason: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AICitation {
  document_id: string;
  application_id: string;
  filename: string;
  section: string;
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
  proposed_action?: AIProposedAction | null;
  divergence_summary?: DivergenceSummary | null;
}

export interface NeedDraft {
  missions: string[];
  must_have_skills: string[];
  learnable_skills: string[];
}

export interface DivergenceSummary {
  consensus_points: Array<{ text: string }>;
  divergence_points: Array<{ text: string }>;
  verification_points: Array<{ text: string }>;
  summary_text: string;
}
