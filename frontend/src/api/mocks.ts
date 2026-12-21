// Fake data, used when VITE_USE_MOCKS=true
import type { Role } from "./enums";
import type { AuditLog, Notification, Page, Ranking, RecruitmentRequest, User } from "./types";

export function mockPage<T>(items: T[]): Page<T> {
  return { items, total: items.length, page: 1, size: 20 };
}

export function mockUser(role: Role): User {
  return {
    id: "u1", email: `${role.toLowerCase()}@doxa.test`, full_name: `Demo ${role}`,
    role, department_id: "d1", skills: [],
  };
}

export const mockRequest: RecruitmentRequest = {
  id: "r1", requester_id: "u1", department_id: "d1",
  title: "Chargé de comptes", reason: "WORKLOAD", locations: ["Oran", "Tlemcen"],
  headcount: 3, target_date: "2027-03-31", missions: "Suivre les nouveaux contrats de l'Ouest",
  must_have_skills: ["Français", "Anglais"], learnable_skills: ["CRM"],
  status: "SUBMITTED", drh_comment: null,
  created_at: "2026-12-20T09:00:00Z", updated_at: "2026-12-20T09:00:00Z",
};

export const mockRanking: Ranking = {
  offer_id: "o1",
  grid_id: "g1",
  candidates: [
    {
      application_id: "a1", candidate_name: "Candidat A", status: "EVALUATED",
      official_score: 15.5, score_spread: 5, has_divergence: true,
      divergence_reasons: ["Écart de 5 points entre évaluateurs"],
      evaluations: [], manager_vote: "PENDING", drh_vote: "PENDING",
    },
  ],
};

export const mockAudit: AuditLog[] = [
  {
    id: "l1", actor_id: "u1", actor_role: "MANAGER", action: "REQUEST_SUBMITTED",
    entity_type: "request", entity_id: "r1", offer_id: null, application_id: null,
    offer_version: null, reason: null, metadata: {}, created_at: "2026-12-20T09:00:00Z",
  },
];

export const mockNotifications: Notification[] = [
  {
    id: "n1", type: "REQUEST_CLARIFICATION", title: "Précisions demandées",
    body: "La demande n'est pas refusée.", entity_type: "request", entity_id: "r1",
    is_read: false, created_at: "2026-12-20T10:00:00Z",
  },
];
