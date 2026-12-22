import type { Role } from "./enums";
import type { Notification, Page, User } from "./types";

export function mockPage<T>(items: T[]): Page<T> {
  return { items, total: items.length, page: 1, size: 20 };
}

export const DEMO_ACCOUNTS: Array<{ role: Role; label: string; email: string }> = [
  { role: "MANAGER", label: "Manager", email: "manager@doxa.local" },
  { role: "DRH", label: "DRH", email: "drh@doxa.local" },
  { role: "RECRUITER", label: "Recruteur", email: "recruiter@doxa.local" },
  { role: "INTERNAL_EVALUATOR", label: "Éval. interne", email: "coordinator@doxa.local" },
  { role: "OPERATIONAL_EVALUATOR", label: "Éval. opérationnel", email: "evaluator@doxa.local" },
];

export function mockUser(role: Role): User {
  return {
    id: `mock-${role.toLowerCase()}`,
    email: `${role.toLowerCase()}@doxa.local`,
    full_name: `Démo ${role}`,
    role,
    department: "Direction Technique",
    skills: ["Architecture", "Python", "React"],
    is_active: true,
  };
}

export const mockNotifications: Notification[] = [
  {
    id: "n1",
    type: "REQUEST_CLARIFICATION",
    title: "Précisions demandées",
    body: "La demande n'est pas refusée — merci de préciser le niveau d'anglais.",
    entity_type: "request",
    entity_id: "r1",
    is_read: false,
    created_at: "2026-12-20T10:00:00Z",
  },
];
