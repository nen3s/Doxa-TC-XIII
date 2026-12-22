import type { Role } from "@/api/enums";

export function getRoleHome(role: Role): string {
  switch (role) {
    case "MANAGER":
      return "/manager";
    case "DRH":
      return "/drh";
    case "RECRUITER":
      return "/recruiter";
    case "INTERNAL_EVALUATOR":
      return "/coordinator";
    case "OPERATIONAL_EVALUATOR":
      return "/evaluator";
    default:
      return "/login";
  }
}
