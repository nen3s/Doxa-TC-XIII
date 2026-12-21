import { Check, AlertCircle, X } from "lucide-react";
import { cn } from "@/lib/utils";

const STEPS = [
  "Besoin exprimé",
  "Validation DRH",
  "Fiche de poste",
  "Stratégie",
  "Réception CV",
  "Présélection",
  "Entretiens",
  "Synthèse",
  "Décision finale",
];

export type StepperState = "normal" | "clarification" | "refused" | "complement";

export function Stepper9({
  currentStep,
  state = "normal",
  compact = false,
  className,
}: {
  currentStep: number; // 1..9
  state?: StepperState;
  compact?: boolean;
  className?: string;
}) {
  if (compact) {
    return (
      <div className={cn("flex items-center gap-1.5", className)} title={`Étape ${currentStep}/9 — ${STEPS[currentStep - 1] ?? ""}`}>
        <div className="flex items-center gap-1">
          {STEPS.map((label, idx) => {
            const step = idx + 1;
            const done = step < currentStep;
            const active = step === currentStep;
            return (
              <span
                key={label}
                className={cn(
                  "h-1.5 w-3.5 rounded-full transition-colors",
                  done && "bg-[#1e5a6e]",
                  active && state === "clarification" && "bg-[#f59e0b]",
                  active && state === "complement" && "bg-[#f59e0b]",
                  active && state === "refused" && "bg-red-500",
                  active && state === "normal" && "bg-[#6ba7a0]",
                  !done && !active && "bg-slate-200"
                )}
              />
            );
          })}
        </div>
        <span className="text-[11px] font-medium text-[#5b6b7a] whitespace-nowrap">
          {currentStep}/9 · {STEPS[currentStep - 1] ?? ""}
        </span>
      </div>
    );
  }

  return (
    <ol className={cn("grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-9", className)}>
      {STEPS.map((label, idx) => {
        const step = idx + 1;
        const done = step < currentStep;
        const active = step === currentStep;
        return (
          <li key={label} className="flex flex-col items-start gap-1.5">
            <div className="flex w-full items-center gap-1.5">
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold",
                  done && "border-[#1e5a6e] bg-[#1e5a6e] text-white",
                  active && state === "normal" && "border-[#1e5a6e] bg-[#e6f0f5] text-[#0d2b45]",
                  active && (state === "clarification" || state === "complement") && "border-[#f59e0b] bg-[#fef3c7] text-[#92400e]",
                  active && state === "refused" && "border-red-500 bg-red-50 text-red-700",
                  !done && !active && "border-slate-200 bg-white text-slate-400"
                )}
              >
                {done ? (
                  <Check className="size-3.5" />
                ) : active && (state === "clarification" || state === "complement") ? (
                  <AlertCircle className="size-3.5" />
                ) : active && state === "refused" ? (
                  <X className="size-3.5" />
                ) : (
                  step
                )}
              </span>
              {idx < STEPS.length - 1 && (
                <span className={cn("h-0.5 flex-1 rounded-full", done ? "bg-[#1e5a6e]" : "bg-slate-200")} />
              )}
            </div>
            <span
              className={cn(
                "text-[11px] leading-tight",
                active ? "font-semibold text-[#0d2b45]" : done ? "font-medium text-[#1e5a6e]" : "text-slate-400"
              )}
            >
              {label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
