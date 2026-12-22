import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  HelpCircle,
  Lock,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import type {
  ApplicationStatus,
  FinalVote,
  InterviewStatus,
  OfferStatus,
  RequestStatus,
} from "@/api/enums";
import { cn } from "@/lib/utils";

type AnyStatus = RequestStatus | OfferStatus | ApplicationStatus | InterviewStatus | FinalVote | string;

interface StyleDef {
  label: string;
  classes: string;
  icon?: typeof CheckCircle2;
}

const REQUEST_STYLES: Record<RequestStatus, StyleDef> = {
  DRAFT: { label: "Brouillon", classes: "bg-slate-100 text-slate-700 border-slate-200", icon: Clock },
  SUBMITTED: { label: "Soumise", classes: "bg-blue-50 text-blue-700 border-blue-200", icon: Clock },
  NEEDS_CLARIFICATION: {
    label: "Précisions demandées ≠ refusée",
    classes: "bg-[#fef3c7] text-[#92400e] border-[#f59e0b]",
    icon: HelpCircle,
  },
  APPROVED: { label: "Approuvée", classes: "bg-emerald-50 text-emerald-700 border-emerald-200", icon: CheckCircle2 },
  REFUSED: { label: "Refusée", classes: "bg-red-50 text-red-700 border-red-200", icon: XCircle },
};

const OFFER_STYLES: Record<OfferStatus, StyleDef> = {
  DRAFT: { label: "Brouillon", classes: "bg-slate-100 text-slate-700 border-slate-200", icon: Clock },
  STRATEGY_PENDING: {
    label: "Stratégie en attente",
    classes: "bg-indigo-50 text-indigo-700 border-indigo-200",
    icon: Clock,
  },
  OPEN: { label: "Ouverte", classes: "bg-emerald-50 text-emerald-700 border-emerald-200", icon: CheckCircle2 },
  CLOSED: {
    label: "Clôturée · Accès révoqué",
    classes: "bg-slate-200 text-slate-800 border-slate-300",
    icon: Lock,
  },
};

const APPLICATION_STYLES: Record<ApplicationStatus, StyleDef> = {
  RECEIVED: { label: "Reçue", classes: "bg-slate-100 text-slate-700 border-slate-200" },
  PRESELECTED: { label: "Présélectionnée", classes: "bg-blue-50 text-blue-700 border-blue-200" },
  REJECTED: { label: "Écartée", classes: "bg-red-50 text-red-700 border-red-200", icon: XCircle },
  INTERVIEW_SCHEDULED: { label: "Entretien planifié", classes: "bg-cyan-50 text-cyan-800 border-cyan-200" },
  EVALUATED: { label: "Évaluée", classes: "bg-violet-50 text-violet-700 border-violet-200" },
  COMPLEMENT_REQUESTED: {
    label: "Complément demandé",
    classes: "bg-[#fef3c7] text-[#92400e] border-[#f59e0b]",
    icon: AlertTriangle,
  },
  FINAL_SELECTED: {
    label: "Retenue",
    classes: "bg-emerald-100 text-emerald-800 border-emerald-300",
    icon: CheckCircle2,
  },
  FINAL_NOT_SELECTED: { label: "Non retenue", classes: "bg-slate-200 text-slate-800 border-slate-300" },
};

const INTERVIEW_STYLES: Record<InterviewStatus, StyleDef> = {
  PROPOSED: { label: "Proposé", classes: "bg-sky-50 text-sky-700 border-sky-200" },
  CONFIRMED: { label: "Confirmé", classes: "bg-emerald-50 text-emerald-700 border-emerald-200", icon: CheckCircle2 },
  RESCHEDULE_REQUESTED: {
    label: "Report demandé",
    classes: "bg-[#fef3c7] text-[#92400e] border-[#f59e0b]",
    icon: RefreshCw,
  },
  CANCELLED_EVALUATOR: {
    label: "Désistement évaluateur",
    classes: "bg-red-100 text-red-800 border-red-300",
    icon: ShieldAlert,
  },
  RESCHEDULED: { label: "Reprogrammé", classes: "bg-violet-50 text-violet-700 border-violet-200", icon: RefreshCw },
  COMPLETED: { label: "Terminé", classes: "bg-slate-100 text-slate-700 border-slate-200", icon: CheckCircle2 },
};

const VOTE_STYLES: Record<FinalVote, StyleDef> = {
  PENDING: { label: "En attente", classes: "bg-slate-100 text-slate-600 border-slate-200", icon: Clock },
  APPROVE: { label: "Approuvé", classes: "bg-emerald-50 text-emerald-700 border-emerald-200", icon: CheckCircle2 },
  REJECT: { label: "Défavorable", classes: "bg-red-50 text-red-700 border-red-200", icon: XCircle },
  REQUEST_COMPLEMENT: {
    label: "Complément",
    classes: "bg-[#fef3c7] text-[#92400e] border-[#f59e0b]",
    icon: HelpCircle,
  },
};

export type BadgeKind = "request" | "offer" | "application" | "interview" | "vote" | "retention" | "ai";

export function StatusBadge({
  status,
  kind,
  className,
}: {
  status: AnyStatus;
  kind: BadgeKind;
  className?: string;
}) {
  let def: StyleDef | undefined;
  if (kind === "request") def = REQUEST_STYLES[status as RequestStatus];
  else if (kind === "offer") def = OFFER_STYLES[status as OfferStatus];
  else if (kind === "application") def = APPLICATION_STYLES[status as ApplicationStatus];
  else if (kind === "interview") def = INTERVIEW_STYLES[status as InterviewStatus];
  else if (kind === "vote") def = VOTE_STYLES[status as FinalVote];
  else if (kind === "retention") {
    def =
      status === "PURGED"
        ? { label: "Purgé (> 1 an)", classes: "bg-slate-200 text-slate-800 border-slate-300", icon: Lock }
        : { label: "Rétention ≤ 1 an", classes: "bg-[#e6f0f5] text-[#1e5a6e] border-[#b7d4e6]", icon: Clock };
  } else if (kind === "ai") {
    def = {
      label: status || "Assistance IA — décision humaine",
      classes: "bg-indigo-50 text-indigo-800 border-indigo-200",
    };
  }

  const resolved = def ?? { label: status, classes: "bg-slate-100 text-slate-700 border-slate-200" };
  const Icon = resolved.icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        resolved.classes,
        className
      )}
    >
      {Icon && <Icon className="size-3.5 shrink-0" aria-hidden="true" />}
      {resolved.label}
    </span>
  );
}
