import type { Role } from "@/api/enums";

export const ROLE_HOME: Record<Role, string> = {
  MANAGER: "/manager",
  DRH: "/drh",
  RECRUITER: "/recruiter",
  INTERNAL_EVALUATOR: "/coordinator",
  OPERATIONAL_EVALUATOR: "/evaluator",
  CANDIDATE: "/c/demo-token",
};
