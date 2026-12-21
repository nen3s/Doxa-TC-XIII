import { Check, AlertCircle, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";

const STEPS = [
  "Besoin",
  "Examen DRH",
  "Fiche",
  "Stratégie",
  "Dossiers",
  "Présélection",
  "Évaluation",
  "Synthèse",
  "Décision",
];

interface Stepper9Props {
  currentStep: number; // 1..9
  state?: "normal" | "clarification" | "blocked";
  compact?: boolean;
}

export function Stepper9({
  currentStep,
  state = "normal",
  compact = false,
}: Stepper9Props) {
  return (
    <ol className="flex w-full items-center gap-1 overflow-x-auto py-1">
      {STEPS.map((label, idx) => {
        const step = idx + 1;
        const isDone = step < currentStep;
        const isCurrent = step === currentStep;
        const isClarification = isCurrent && state === "clarification";
        const isBlocked = isCurrent && state === "blocked";

        return (
          <li key={label} className="flex min-w-0 flex-1 items-center gap-1">
            <div className="flex flex-col items-center gap-1 text-center">
              <span
                className={cn(
                  "flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold",
                  isDone && "border-emerald-600 bg-emerald-600 text-white",
                  isCurrent &&
                    !isClarification &&
                    !isBlocked &&
                    "border-blue-600 bg-blue-50 text-blue-700",
                  isClarification &&
                    "border-amber-500 bg-amber-50 text-amber-800",
                  isBlocked && "border-red-600 bg-red-50 text-red-700",
                  !isDone && !isCurrent && "border-slate-200 bg-white text-slate-400",
                )}
              >
                {isDone ? (
                  <Check className="h-3.5 w-3.5" />
                ) : isClarification ? (
                  <RotateCcw className="h-3 w-3" />
                ) : isBlocked ? (
                  <AlertCircle className="h-3 w-3" />
                ) : (
                  step
                )}
              </span>
              {!compact && (
                <span
                  className={cn(
                    "whitespace-nowrap text-[10px]",
                    isCurrent ? "font-semibold text-slate-900" : "text-slate-500",
                  )}
                >
                  {label}
                </span>
              )}
            </div>
            {step < STEPS.length && (
              <div
                className={cn(
                  "h-0.5 flex-1",
                  isDone ? "bg-emerald-500" : "bg-slate-200",
                )}
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}
