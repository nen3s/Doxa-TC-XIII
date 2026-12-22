import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[1.1px] text-[#1e5a6e]">
          {eyebrow}
        </p>
        <h1 className="mt-1 text-[28px] font-semibold leading-9 tracking-[-0.25px] text-[#0d2b45]">
          {title}
        </h1>
        {subtitle && <p className="mt-0.5 text-sm text-[#5b6b7a]">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function KpiCard({
  label,
  value,
  hint,
  tone = "default",
  icon,
  onClick,
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "default" | "amber" | "teal" | "red" | "emerald";
  icon?: ReactNode;
  onClick?: () => void;
}) {
  const Tag = onClick ? "button" : "div";
  return (
    <Tag
      type={onClick ? "button" : undefined}
      onClick={onClick}
      className={cn(
        "flex w-full flex-col items-start rounded-2xl border p-5 text-left transition-all doxa-card-shadow",
        onClick && "cursor-pointer hover:-translate-y-0.5 hover:border-[#1e5a6e]/40",
        tone === "default" && "border-[#e2e8f0] bg-white",
        tone === "amber" && "border-[#f59e0b] bg-[#fef3c7]/65",
        tone === "teal" && "border-[#b7d4e6] bg-[#e6f0f5]/60",
        tone === "red" && "border-red-200 bg-red-50/70",
        tone === "emerald" && "border-emerald-200 bg-emerald-50/70"
      )}
    >
      <div className="flex w-full items-center justify-between gap-2">
        <span
          className={cn(
            "text-xs font-medium",
            tone === "amber" ? "text-[#92400e]" : tone === "red" ? "text-red-800" : "text-[#5b6b7a]"
          )}
        >
          {label}
        </span>
        {icon && <span className="shrink-0">{icon}</span>}
      </div>
      <span
        className={cn(
          "mt-2 text-2xl font-semibold tracking-tight",
          tone === "amber" ? "text-[#92400e]" : tone === "red" ? "text-red-800" : "text-[#0d2b45]"
        )}
      >
        {value}
      </span>
      {hint && (
        <span
          className={cn(
            "mt-1 text-xs",
            tone === "amber" ? "text-[#92400e]/80" : tone === "red" ? "text-red-700/80" : "text-[#5b6b7a]"
          )}
        >
          {hint}
        </span>
      )}
    </Tag>
  );
}

export function SurfaceCard({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("rounded-2xl border border-[#e2e8f0] bg-white doxa-card-shadow", className)}>
      {children}
    </div>
  );
}

export function formatDateFr(iso?: string | null) {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(new Date(iso));
}

export function formatDateTimeFr(iso?: string | null) {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("fr-FR", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}
