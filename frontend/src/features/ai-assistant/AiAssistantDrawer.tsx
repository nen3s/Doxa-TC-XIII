import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, FileText, Send, Sparkles, X } from "lucide-react";
import { cancelAiAction, confirmAiAction, isMockAi, sendAiChat } from "@/api/ai";
import type { Role } from "@/api/enums";
import type { AIResponse } from "@/api/types";
import { MockAiNotice } from "@/components/MockAiNotice";
import { ROLE_LABELS } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const QUICK_PROMPTS: Record<Exclude<Role, "CANDIDATE">, string[]> = {
  RECRUITER: [
    "Quels candidats ont une vraie expérience Power BI en banque ?",
    "Rédige un brouillon pour cette offre",
  ],
  INTERNAL_EVALUATOR: [
    "Reprogramme les entretiens annulés de Mehdi",
    "Organise les entretiens des candidats présélectionnés",
  ],
  OPERATIONAL_EVALUATOR: [
    "Prépare les questions de mon prochain entretien",
    "Je suis indisponible demain",
  ],
  MANAGER: ["Aide-moi à structurer un besoin de recrutement"],
  DRH: ["Résume les divergences entre évaluateurs sur cette offre"],
};

interface ChatTurn {
  id: string;
  sender: "user" | "ai";
  text: string;
  response?: AIResponse;
  actionHandled?: "confirmed" | "cancelled";
  actionResult?: string;
  actionPending?: boolean;
}

function getMockAiReply(role: Exclude<Role, "CANDIDATE">, prompt: string): AIResponse {
  if (role === "INTERNAL_EVALUATOR" || prompt.toLowerCase().includes("reprogramm")) {
    return {
      session_id: "sess-demo",
      message:
        "J'ai analysé les disponibilités des évaluateurs compétents et la contrainte de Sarah (« examen mardi »). Voici la proposition avant exécution :",
      proposed_action: {
        action_id: `act-${Date.now()}`,
        type: "RESCHEDULE_INTERVIEWS",
        summary: "Reprogrammer 2 entretiens suite à l'indisponibilité de Mehdi",
        diff_rows: [
          { label: "Sarah Boudiaf", before: "Mar 14h (Mehdi)", after: "Jeu 10h (Karim)" },
          { label: "Amina Khelifi", before: "Mar 15h (Mehdi)", after: "Jeu 14h (Karim)" },
        ],
        payload: {},
        requires_confirmation: true,
      },
    };
  }

  return {
    session_id: "sess-demo",
    message:
      "Voici les éléments vérifiés dans vos dossiers autorisés. Attention : l'un des profils ne possède qu'une formation courte de 2 jours.",
    citations: [
      {
        document_id: "doc-1",
        application_id: "app-1",
        filename: "CV_Sarah_Boudiaf.pdf",
        section: "Expériences · p. 2",
        excerpt:
          "2023–2025 : Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power BI...",
        warning: null,
      },
      {
        document_id: "doc-2",
        application_id: "app-2",
        filename: "CV_Karim_Mansouri.pdf",
        section: "Formation · p. 1",
        excerpt: "2024 : Formation intensive Power BI (2 jours).",
        warning: "Preuve faible — formation 2 jours",
      },
    ],
  };
}

export function AiAssistantDrawer({
  open,
  onClose,
  role,
  offerId,
}: {
  open: boolean;
  onClose: () => void;
  role: Exclude<Role, "CANDIDATE">;
  offerId?: string;
}) {
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const isMockMode = isMockAi();

  const chatMutation = useMutation({
    mutationFn: async (message: string) => {
      if (isMockMode) {
        return getMockAiReply(role, message);
      }
      return sendAiChat({ session_id: sessionId, offer_id: offerId, message });
    },
    onSuccess: (res) => {
      setErrorMsg(null);
      setSessionId(res.session_id);
      setTurns((prev) => [
        ...prev,
        { id: `ai-${Date.now()}`, sender: "ai", text: res.message, response: res },
      ]);
    },
    onError: (err) => {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Service momentanément indisponible — réessayer",
      );
    },
  });

  async function handleSend(text: string) {
    const clean = text.trim();
    if (!clean) return;
    setTurns((prev) => [...prev, { id: `u-${Date.now()}`, sender: "user", text: clean }]);
    setInput("");
    chatMutation.mutate(clean);
  }

  function updateTurn(turnId: string, changes: Partial<ChatTurn>) {
    setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, ...changes } : t)));
  }

  async function settleAction(turnId: string, settle: () => Promise<Partial<ChatTurn>>) {
    setErrorMsg(null);
    updateTurn(turnId, { actionPending: true });
    try {
      updateTurn(turnId, await settle());
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "L'action n'a pas abouti — réessayer");
    } finally {
      updateTurn(turnId, { actionPending: false });
    }
  }

  async function handleConfirmAction(turnId: string, actionId: string) {
    await settleAction(turnId, async () => {
      const { message } = await confirmAiAction(actionId);
      return { actionHandled: "confirmed", actionResult: message };
    });
    await queryClient.invalidateQueries();
  }

  async function handleCancelAction(turnId: string, actionId: string) {
    await settleAction(turnId, async () => {
      await cancelAiAction(actionId);
      return { actionHandled: "cancelled" };
    });
  }

  if (!open) return null;

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-[#e2e8f0] bg-white shadow-2xl">
      {/* Deep Ocean header (Figma 124:393) */}
      <div className="flex items-start justify-between bg-[#0d2b45] px-4 py-3.5 text-white">
        <div className="flex items-start gap-2.5">
          <div className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-lg bg-[#6ba7a0] text-[#0d2b45]">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <p className="text-sm font-semibold">Assistant IA Doxa</p>
              <span className="rounded-md bg-white/15 px-1.5 py-0.5 text-[10px] font-medium text-[#b7d4e6]">
                HITL
              </span>
            </div>
            <p className="text-[11px] text-[#b7d4e6]/85">Rôle : {ROLE_LABELS[role]}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md p-1 text-[#b7d4e6] hover:bg-white/10 hover:text-white"
          aria-label="Fermer l'assistant IA"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Mandatory transparency bar */}
      <div className="flex items-center justify-between border-b border-[#e2e8f0] bg-[#eef3f7] px-4 py-2 text-[11px] text-[#0d2b45]">
        <span className="font-medium">Assistance IA — ne remplace pas la décision humaine</span>
        <span className="text-[#5b6b7a]">RAG v2</span>
      </div>

      {isMockMode && (
        <div className="border-b border-[#e2e8f0] px-4 py-2">
          <MockAiNotice />
        </div>
      )}

      {/* Quick prompts */}
      <div className="border-b border-[#e2e8f0] bg-[#f7f9fb] px-4 py-2.5">
        <div className="flex flex-wrap gap-1.5">
          {(QUICK_PROMPTS[role] ?? []).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => handleSend(p)}
              className="rounded-full border border-[#e2e8f0] bg-white px-2.5 py-1 text-left text-[11px] text-[#0d2b45] hover:bg-[#eef3f7]"
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation thread */}
      <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs">
        {turns.length === 0 && (
          <p className="py-10 text-center text-[#5b6b7a]">
            Posez une question sur les dossiers autorisés ou demandez une planification.
          </p>
        )}

        {turns.map((turn) => (
          <div
            key={turn.id}
            className={`space-y-2 ${turn.sender === "user" ? "text-right" : "text-left"}`}
          >
            <div
              className={`inline-block max-w-[92%] rounded-2xl text-left whitespace-pre-line px-3.5 py-2.5 ${
                turn.sender === "user"
                  ? "bg-[#0d2b45] text-white"
                  : "border border-[#e2e8f0] bg-[#f7f9fb] text-[#0d2b45]"
              }`}
            >
              {turn.text}
            </div>

            {/* CV Citations */}
            {turn.response?.citations?.map((cit) => (
              <div
                key={`${cit.document_id}-${cit.section}-${cit.excerpt}`}
                className="rounded-xl border border-[#e2e8f0] bg-white p-3 text-left"
              >
                <div className="flex flex-wrap items-center justify-between gap-1">
                  <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-[#0d2b45]">
                    <FileText className="h-3.5 w-3.5 text-[#1e5a6e]" />
                    [{cit.filename} · {cit.section}]
                  </span>
                  {cit.warning ? (
                    <Badge
                      variant="outline"
                      className="border-amber-300 bg-amber-50 text-[10px] text-amber-900"
                    >
                      <AlertTriangle className="mr-1 h-3 w-3" />
                      {cit.warning}
                    </Badge>
                  ) : (
                    <Badge
                      variant="outline"
                      className="border-emerald-200 bg-emerald-50 text-[10px] text-emerald-800"
                    >
                      Preuve directe
                    </Badge>
                  )}
                </div>
                <p className="mt-1.5 italic text-[#5b6b7a]">« {cit.excerpt} »</p>
              </div>
            ))}

            {/* HITL Proposed Action Card (Figma 124:393) */}
            {turn.response?.proposed_action && (
              <div className="space-y-2.5 rounded-2xl border border-[#1e5a6e]/30 bg-[#eef3f7]/60 p-3.5 text-left">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold text-[#0d2b45]">
                    Confirmation requise avant modification
                  </p>
                  <Badge variant="outline" className="border-[#1e5a6e]/30 bg-white text-[10px]">
                    HITL · Audit tracé
                  </Badge>
                </div>
                <p className="text-[11px] text-[#5b6b7a]">{turn.response.proposed_action.summary}</p>

                {turn.response.proposed_action.diff_rows && (
                  <div className="overflow-hidden rounded-xl border border-[#e2e8f0] bg-white">
                    <table className="w-full text-[11px]">
                      <thead className="bg-[#f7f9fb] text-[#5b6b7a]">
                        <tr>
                          <th className="px-2.5 py-1.5 text-left">Élément</th>
                          <th className="px-2.5 py-1.5 text-left">Avant</th>
                          <th className="px-2.5 py-1.5 text-left">Après</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#f1f5f8]">
                        {turn.response.proposed_action.diff_rows.map((row) => (
                          <tr key={row.label}>
                            <td className="px-2.5 py-1.5 font-medium text-[#0d2b45]">
                              {row.label}
                            </td>
                            <td className="px-2.5 py-1.5 text-[#5b6b7a] line-through">
                              {row.before}
                            </td>
                            <td className="px-2.5 py-1.5 font-semibold text-[#1e5a6e]">
                              {row.after}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {turn.actionHandled ? (
                  <p className="flex items-center gap-1 font-semibold text-emerald-800">
                    <Check className="h-3.5 w-3.5" />
                    {turn.actionHandled === "confirmed"
                      ? (turn.actionResult ?? "Action exécutée et vues actualisées.")
                      : "Proposition annulée — aucune modification effectuée."}
                  </p>
                ) : (
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      size="sm"
                      disabled={turn.actionPending}
                      onClick={() =>
                        handleConfirmAction(turn.id, turn.response!.proposed_action!.action_id)
                      }
                      className="rounded-lg bg-[#1e5a6e] text-xs text-white hover:bg-[#164656]"
                    >
                      <Check className="mr-1 h-3.5 w-3.5" />
                      Confirmer et exécuter
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={turn.actionPending}
                      onClick={() =>
                        handleCancelAction(turn.id, turn.response!.proposed_action!.action_id)
                      }
                      className="text-xs text-red-600 hover:bg-red-50 hover:text-red-700"
                    >
                      <X className="mr-1 h-3.5 w-3.5" />
                      Annuler
                    </Button>
                  </div>
                )}
              </div>
            )}
          </div>
        ))}

        {chatMutation.isPending && (
          <p className="text-[#5b6b7a]">L&apos;assistant analyse votre demande...</p>
        )}

        {errorMsg && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-red-800">
            {errorMsg}
          </div>
        )}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend(input);
        }}
        className="flex gap-2 border-t border-[#e2e8f0] p-3"
      >
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Posez une question sur les dossiers de cette offre..."
          className="rounded-xl bg-[#f7f9fb] text-xs"
        />
        <Button
          type="submit"
          size="sm"
          disabled={chatMutation.isPending}
          className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
        >
          Envoyer
          <Send className="ml-1.5 h-3.5 w-3.5" />
        </Button>
      </form>
    </div>
  );
}
