import { X, Sparkles } from "lucide-react";
import { useAiDrawer } from "./AiDrawerContext";
import { useAuth } from "@/auth";
import { ROLE_LABELS } from "@/api/enums";

export function AiDrawerHost() {
  const { open, setOpen } = useAiDrawer();
  const { user } = useAuth();

  // Never render for Candidate or unauthenticated users
  if (!open || !user || user.role === "CANDIDATE") return null;

  return (
    <div className="fixed inset-y-0 right-0 z-40 flex w-full max-w-md flex-col border-l border-[#e2e8f0] bg-white shadow-2xl">
      <div className="flex items-center justify-between border-b border-[#e2e8f0] bg-[#0d2b45] px-5 py-4 text-white">
        <div className="flex items-center gap-2.5">
          <div className="flex size-8 items-center justify-center rounded-lg bg-[#6ba7a0] text-[#0d2b45]">
            <Sparkles className="size-4" />
          </div>
          <div>
            <p className="text-sm font-semibold">Assistant IA Doxa</p>
            <p className="text-[11px] text-[#b7d4e6]">{ROLE_LABELS[user.role]} · HITL actif</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="rounded-lg p-1.5 text-[#b7d4e6] hover:bg-white/10 hover:text-white"
          aria-label="Fermer l'assistant IA"
        >
          <X className="size-4" />
        </button>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
        <div className="mb-3 flex size-12 items-center justify-center rounded-2xl bg-[#e6f0f5] text-[#1e5a6e]">
          <Sparkles className="size-6" />
        </div>
        <h3 className="text-base font-semibold text-[#0d2b45]">Assistant IA &amp; cartes HITL</h3>
        <p className="mt-1.5 text-sm text-[#5b6b7a]">
          Le tiroir conversationnel complet (RAG avec citations cliquables et confirmation humaine
          Avant → Après) sera branché dans la branche <code>feat/frontend-ai-assistant</code>.
        </p>
      </div>
    </div>
  );
}
