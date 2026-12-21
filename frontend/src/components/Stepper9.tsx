import { cn } from "@/lib/utils";

const STEPS = [
  "1. Besoin",
  "2. DRH",
  "3. Fiche",
  "4. Stratégie",
  "5. Présél.",
  "6. Entretiens",
  "7. Éval.",
  "8. Synthèse",
  "9. Décision",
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
    <ol className="grid w-full grid-cols-9 gap-1.5 pt-1">
      {STEPS.map((rawLabel, idx) => {
        const step = idx + 1;
        const isDone = step < currentStep;
        const isCurrent = step === currentStep;
        const isClarification = isCurrent && state === "clarification";
        const isBlocked = isCurrent && state === "blocked";

        const label =
          step === 2 && isClarification
            ? "2. Retour DRH"
            : step === 2 && isBlocked
              ? "2. Refusée"
              : rawLabel;

        return (
          <li key={rawLabel} className="min-w-0 space-y-1">
            <div
              className={cn(
                "h-1.5 w-full rounded-full transition-colors",
                isDone && "bg-[#6ba7a0]",
                isCurrent && !isClarification && !isBlocked && "bg-[#1e5a6e]",
                isClarification && "bg-amber-500",
                isBlocked && "bg-red-500",
                !isDone && !isCurrent && "bg-[#e2e8f0]",
              )}
            />
            {!compact && (
              <p
                className={cn(
                  "truncate text-[10px] leading-tight",
                  isClarification
                    ? "font-semibold text-amber-700"
                    : isBlocked
                      ? "font-semibold text-red-600"
                      : isCurrent
                        ? "font-semibold text-[#0d2b45]"
                        : "text-[#5b6b7a]",
                )}
              >
                {label}
              </p>
            )}
          </li>
        );
      })}
    </ol>
  );
}
