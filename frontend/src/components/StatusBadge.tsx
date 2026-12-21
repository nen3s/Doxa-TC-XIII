import { HelpCircle, Lock } from "lucide-react";
import type {
  ApplicationStatus,
  FinalVote,
  InterviewStatus,
  InterviewType,
  OfferStatus,
  RequestStatus,
  Role,
} from "@/api/enums";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

type AnyStatus =
  | RequestStatus
  | OfferStatus
  | ApplicationStatus
  | InterviewStatus
  | FinalVote;

interface StatusStyle {
  label: string;
  className: string;
  icon?: "question" | "lock";
  title?: string;
}

const STATUS_MAP: Record<AnyStatus, StatusStyle> = {
  // RequestStatus
  DRAFT: { label: "Brouillon", className: "bg-slate-100 text-slate-700 border-slate-200" },
  SUBMITTED: { label: "Soumise", className: "bg-blue-100 text-blue-800 border-blue-200" },
  NEEDS_CLARIFICATION: {
    label: "Précisions demandées",
    className: "bg-amber-100 text-amber-900 border-amber-300",
    icon: "question",
    title: "Précisions demandées ≠ refusée",
  },
  APPROVED: { label: "Approuvée", className: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  REFUSED: { label: "Refusée", className: "bg-red-100 text-red-800 border-red-200" },

  // OfferStatus
  STRATEGY_PENDING: {
    label: "Stratégie en attente",
    className: "bg-indigo-100 text-indigo-800 border-indigo-200",
  },
  OPEN: { label: "Ouverte", className: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  CLOSED: {
    label: "Clôturée — Accès révoqué",
    className: "bg-slate-200 text-slate-800 border-slate-300",
    icon: "lock",
    title: "Accès évaluateurs révoqué",
  },

  // ApplicationStatus
  RECEIVED: { label: "Reçue", className: "bg-slate-100 text-slate-700 border-slate-200" },
  PRESELECTED: { label: "Présélectionnée", className: "bg-blue-100 text-blue-800 border-blue-200" },
  REJECTED: { label: "Écartée", className: "bg-red-100 text-red-800 border-red-200" },
  INTERVIEW_SCHEDULED: {
    label: "Entretien planifié",
    className: "bg-cyan-100 text-cyan-800 border-cyan-200",
  },
  EVALUATED: { label: "Évaluée", className: "bg-violet-100 text-violet-800 border-violet-200" },
  COMPLEMENT_REQUESTED: {
    label: "Complément demandé",
    className: "bg-amber-100 text-amber-900 border-amber-300",
  },
  FINAL_SELECTED: {
    label: "Retenu(e)",
    className: "bg-emerald-100 text-emerald-900 border-emerald-300",
  },
  FINAL_NOT_SELECTED: {
    label: "Non retenu(e)",
    className: "bg-slate-200 text-slate-700 border-slate-300",
  },

  // InterviewStatus
  PROPOSED: { label: "Proposé", className: "bg-sky-100 text-sky-800 border-sky-200" },
  CONFIRMED: { label: "Confirmé", className: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  RESCHEDULE_REQUESTED: {
    label: "Report demandé",
    className: "bg-amber-100 text-amber-900 border-amber-300",
  },
  CANCELLED_EVALUATOR: {
    label: "Annulé (évaluateur)",
    className: "bg-red-600 text-white border-red-700",
  },
  RESCHEDULED: { label: "Reprogrammé", className: "bg-violet-100 text-violet-800 border-violet-200" },
  COMPLETED: { label: "Terminé", className: "bg-slate-100 text-slate-700 border-slate-200" },

  // FinalVote
  PENDING: { label: "En attente", className: "bg-slate-100 text-slate-700 border-slate-200" },
  APPROVE: { label: "Favorable", className: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  REJECT: { label: "Défavorable", className: "bg-red-100 text-red-800 border-red-200" },
  REQUEST_COMPLEMENT: {
    label: "Complément requis",
    className: "bg-amber-100 text-amber-900 border-amber-300",
  },
};

export const ROLE_LABELS: Record<Role, string> = {
  MANAGER: "Manager",
  DRH: "DRH",
  RECRUITER: "Recruteur",
  INTERNAL_EVALUATOR: "Évaluateur interne",
  OPERATIONAL_EVALUATOR: "Évaluateur opérationnel",
  CANDIDATE: "Candidat",
};

export const INTERVIEW_TYPE_LABELS: Record<InterviewType, string> = {
  HR: "Entretien RH",
  TECHNICAL: "Entretien technique",
  PRACTICAL_TEST: "Test pratique",
  MANAGER: "Entretien Manager",
};

export function StatusBadge({
  status,
  className,
}: {
  status: AnyStatus;
  className?: string;
}) {
  const cfg = STATUS_MAP[status] ?? {
    label: status,
    className: "bg-slate-100 text-slate-700 border-slate-200",
  };

  return (
    <Badge
      variant="outline"
      title={cfg.title}
      className={cn("gap-1 font-medium", cfg.className, className)}
    >
      {cfg.icon === "question" && <HelpCircle className="h-3 w-3" />}
      {cfg.icon === "lock" && <Lock className="h-3 w-3" />}
      {cfg.label}
    </Badge>
  );
}
