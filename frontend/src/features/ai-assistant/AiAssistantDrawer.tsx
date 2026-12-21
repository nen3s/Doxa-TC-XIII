import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Bot, Check, FileText, Send, X } from "lucide-react";
import { cancelAiAction, confirmAiAction, sendAiChat } from "@/api/ai";
import { tokenStore, USE_MOCKS } from "@/api/client";
import type { Role } from "@/api/enums";
import type { AIResponse } from "@/api/types";
import { ROLE_LABELS } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const QUICK_PROMPTS: Record<Exclude<Role, "CANDIDATE">, string[]> = {
  RECRUITER: [
    "Quels candidats ont une vraie expérience Power BI en banque ?",
    "Résume les points forts et alertes de présélection.",
  ],
  INTERNAL_EVALUATOR: [
    "Reprogramme les entretiens de Mehdi vers des créneaux libres",
    "Organise les entretiens des candidats présélectionnés",
  ],
  OPERATIONAL_EVALUATOR: [
    "Résume le parcours du candidat sur mes compétences assignées",
  ],
  MANAGER: ["Aide-moi à structurer ce besoin de recrutement"],
  DRH: ["Résume les divergences entre évaluateurs sur cette offre"],
};

interface ChatTurn {
  id: string;
  sender: "user" | "ai";
  text: string;
  response?: AIResponse;
  actionHandled?: "confirmed" | "cancelled";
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
      "J'ai trouvé 2 profils mentionnant Power BI dans vos offres autorisées. Attention : l'un d'eux ne possède qu'une formation courte de 2 jours.",
    citations: [
      {
        document_id: "doc-1",
        application_id: "app-1",
        filename: "CV_Sarah_Boudiaf.pdf",
        section: "EXPERIENCE",
        excerpt:
          "2023–2025 : Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power BI...",
        warning: null,
      },
      {
        document_id: "doc-2",
        application_id: "app-2",
        filename: "CV_Karim_Mansouri.pdf",
        section: "EDUCATION_TRAINING",
        excerpt: "2024 : Formation intensive Power BI (2 jours).",
        warning: "Formation courte uniquement (2 jours)",
      },
    ],
  };
}

export function AiAssistantDrawer({
  open,
  onClose,
  role,
}: {
  open: boolean;
  onClose: () => void;
  role: Exclude<Role, "CANDIDATE">;
}) {
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const isMockMode = USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

  const chatMutation = useMutation({
    mutationFn: async (message: string) => {
      if (isMockMode) {
        return getMockAiReply(role, message);
      }
      return sendAiChat({ session_id: sessionId, message });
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
          : "Service IA momentanément indisponible — veuillez réessayer.",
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

  async function handleConfirmAction(turnId: string, actionId: string) {
    if (!isMockMode) {
      await confirmAiAction(actionId);
    }
    setTurns((prev) =>
      prev.map((t) => (t.id === turnId ? { ...t, actionHandled: "confirmed" } : t)),
    );
    await queryClient.invalidateQueries();
  }

  async function handleCancelAction(turnId: string, actionId: string) {
    if (!isMockMode) {
      await cancelAiAction(actionId);
    }
    setTurns((prev) =>
      prev.map((t) => (t.id === turnId ? { ...t, actionHandled: "cancelled" } : t)),
    );
  }

  if (!open) return null;

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l bg-white shadow-2xl">
      <div className="flex items-center justify-between border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <Bot className="h-5 w-5 text-indigo-600" />
          <div>
            <p className="text-sm font-semibold text-slate-900">Assistant IA Doxa</p>
            <p className="text-[11px] text-slate-500">
              Rôle : {ROLE_LABELS[role]} · Validation humaine requise
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md p-1 text-slate-500 hover:bg-slate-100"
          aria-label="Fermer l'assistant IA"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Quick prompts */}
      <div className="border-b bg-slate-50 px-4 py-2.5">
        <p className="mb-1.5 text-[11px] font-medium text-slate-500">Suggestions :</p>
        <div className="flex flex-wrap gap-1.5">
          {(QUICK_PROMPTS[role] ?? []).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => handleSend(p)}
              className="rounded-full border bg-white px-2.5 py-1 text-left text-[11px] text-slate-700 hover:bg-slate-100"
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation thread */}
      <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs">
        {turns.length === 0 && (
          <p className="py-10 text-center text-slate-400">
            Posez une question sur vos dossiers autorisés ou demandez une planification.
          </p>
        )}

        {turns.map((turn) => (
          <div
            key={turn.id}
            className={`space-y-2 ${turn.sender === "user" ? "text-right" : "text-left"}`}
          >
            <div
              className={`inline-block max-w-[92%] rounded-xl px-3 py-2 ${
                turn.sender === "user"
                  ? "bg-slate-900 text-white"
                  : "border bg-slate-50 text-slate-800"
              }`}
            >
              {turn.text}
            </div>

            {/* CV Citations */}
            {turn.response?.citations?.map((cit) => (
              <div
                key={`${cit.document_id}-${cit.section}`}
                className="rounded-lg border border-slate-200 bg-white p-2.5 text-left"
              >
                <div className="flex flex-wrap items-center justify-between gap-1">
                  <span className="inline-flex items-center gap-1 font-semibold text-slate-800">
                    <FileText className="h-3.5 w-3.5 text-blue-600" />
                    {cit.filename} · {cit.section}
                  </span>
                  {cit.warning && (
                    <Badge
                      variant="outline"
                      className="border-amber-300 bg-amber-50 text-[10px] text-amber-900"
                    >
                      <AlertTriangle className="mr-1 h-3 w-3" />
                      {cit.warning}
                    </Badge>
                  )}
                </div>
                <p className="mt-1 italic text-slate-600">« {cit.excerpt} »</p>
              </div>
            ))}

            {/* HITL Proposed Action Card */}
            {turn.response?.proposed_action && (
              <div className="space-y-2 rounded-xl border border-amber-300 bg-amber-50/70 p-3 text-left">
                <p className="font-semibold text-amber-950">
                  Action proposée (confirmation requise) : {turn.response.proposed_action.summary}
                </p>

                {turn.response.proposed_action.diff_rows && (
                  <div className="overflow-hidden rounded-lg border border-amber-200 bg-white">
                    <table className="w-full text-[11px]">
                      <thead className="bg-amber-100/60 text-amber-950">
                        <tr>
                          <th className="px-2 py-1 text-left">Candidat</th>
                          <th className="px-2 py-1 text-left">Avant</th>
                          <th className="px-2 py-1 text-left">Après</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-amber-100">
                        {turn.response.proposed_action.diff_rows.map((row) => (
                          <tr key={row.label}>
                            <td className="px-2 py-1 font-medium">{row.label}</td>
                            <td className="px-2 py-1 text-slate-500 line-through">{row.before}</td>
                            <td className="px-2 py-1 font-semibold text-emerald-800">{row.after}</td>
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
                      ? "Action exécutée et vues actualisées."
                      : "Proposition annulée — aucune modification effectuée."}
                  </p>
                ) : (
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      size="sm"
                      onClick={() =>
                        handleConfirmAction(turn.id, turn.response!.proposed_action!.action_id)
                      }
                    >
                      Confirmer et exécuter
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        handleCancelAction(turn.id, turn.response!.proposed_action!.action_id)
                      }
                    >
                      Annuler
                    </Button>
                  </div>
                )}
              </div>
            )}
          </div>
        ))}

        {chatMutation.isPending && (
          <p className="text-slate-500">L&apos;assistant analyse votre demande...</p>
        )}

        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-red-800">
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
        className="flex gap-2 border-t p-3"
      >
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Posez une question..."
          className="text-xs"
        />
        <Button type="submit" size="sm" disabled={chatMutation.isPending}>
          <Send className="h-4 w-4" />
        </Button>
      </form>
    </div>
  );
}
