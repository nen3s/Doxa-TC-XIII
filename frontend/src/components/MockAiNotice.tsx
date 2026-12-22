import { AlertTriangle } from "lucide-react";
import { isMockAi } from "@/api/ai";

/** Bandeau du mode démo : le texte affiché n'a pas été produit par l'IA. */
export function MockAiNotice() {
  if (!isMockAi()) return null;
  return (
    <p
      role="status"
      className="flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900"
    >
      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
      Mode démo : réponse fictive, l&apos;IA n&apos;est pas appelée.
    </p>
  );
}
