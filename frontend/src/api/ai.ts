import { aiApi, tokenStore, USE_MOCKS } from "./client";
import type { AIResponse, DivergenceSummary, Id, JobOffer, NeedDraft } from "./types";

/** Vrai quand les réponses sont écrites à l'avance : l'interface doit alors le signaler. */
export const isMockAi = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

/** Agent 1 : structure un besoin décrit en texte libre. */
export async function draftNeed(text: string): Promise<NeedDraft> {
  if (isMockAi()) {
    return {
      missions: ["Piloter les livrables prioritaires", "Collaborer avec les équipes métier"],
      must_have_skills: ["Autonomie", "Esprit d'analyse"],
      learnable_skills: ["Outils internes Doxa"],
    };
  }
  const response = await aiApi.post<AIResponse>("/ai/draft-request", { text });
  return JSON.parse(response.message) as NeedDraft;
}

/** Agent 1 : rédige un brouillon d'annonce à partir de l'offre validée. */
export async function draftOffer(offer: JobOffer): Promise<string> {
  if (isMockAi()) {
    return "Rejoignez l'équipe Data & BI pour piloter nos tableaux de bord et accompagner les métiers.";
  }
  const version = offer.current_version;
  const response = await aiApi.post<AIResponse>("/ai/draft-offer", {
    text: [
      `Intitulé : ${version?.title}`,
      `Missions : ${version?.description}`,
      `Lieux : ${version?.locations.join(", ")}`,
      `Qualifications : ${version?.qualifications}`,
      `Conditions : ${version?.conditions}`,
    ]
      .join("\n")
      .slice(0, 4000),
  });
  const draft = JSON.parse(response.message) as { missions: string[] };
  return draft.missions.join("\n");
}

/** Agent 4 : compare les avis déjà enregistrés sur une candidature. */
export async function summarizeDivergence(applicationId: Id): Promise<DivergenceSummary> {
  if (isMockAi()) {
    return {
      consensus_points: [{ text: "Solide maîtrise SQL et raisonnement." }],
      divergence_points: [{ text: "Note technique élevée, réserves du manager sur le métier." }],
      verification_points: [{ text: "Expérience métier directe." }],
      summary_text: "",
    };
  }
  const response = await aiApi.post<AIResponse>(`/ai/divergence-summary/${applicationId}`, {});
  return response.divergence_summary!;
}

export async function sendAiChat(payload: {
  session_id?: string;
  offer_id?: Id;
  message: string;
}): Promise<AIResponse> {
  if (isMockAi()) {
    return {
      session_id: payload.session_id ?? "mock-session",
      message: "Mode démo actif — connectez le service IA sur le port 8001 pour les réponses réelles.",
    };
  }
  return aiApi.post<AIResponse>("/ai/chat", payload);
}

export async function confirmAiAction(actionId: string): Promise<{ message: string }> {
  if (isMockAi()) return { message: "Action confirmée (mode démo)." };
  return aiApi.post<{ message: string }>(`/ai/actions/${actionId}/confirm`);
}

export async function cancelAiAction(actionId: string): Promise<void> {
  if (isMockAi()) return;
  await aiApi.post(`/ai/actions/${actionId}/cancel`);
}

export async function checkAiHealth(): Promise<{ status: string }> {
  if (isMockAi()) return { status: "ok" };
  return aiApi.get<{ status: string }>("/ai/health");
}
