import { aiApi, USE_MOCKS } from "./client";
import type { AIResponse, Id } from "./types";

export async function sendAiChat(payload: {
  session_id?: string;
  offer_id?: Id;
  message: string;
}): Promise<AIResponse> {
  if (USE_MOCKS) {
    return {
      session_id: payload.session_id ?? "mock-session",
      message: "Mode démo actif — connectez le service IA sur le port 8001 pour les réponses réelles.",
    };
  }
  return aiApi.post<AIResponse>("/ai/chat", payload);
}

export async function confirmAiAction(actionId: string): Promise<{ message: string }> {
  if (USE_MOCKS) return { message: "Action confirmée (mode démo)." };
  return aiApi.post<{ message: string }>(`/ai/actions/${actionId}/confirm`);
}

export async function cancelAiAction(actionId: string): Promise<void> {
  if (USE_MOCKS) return;
  await aiApi.post(`/ai/actions/${actionId}/cancel`);
}

export async function checkAiHealth(): Promise<{ status: string }> {
  if (USE_MOCKS) return { status: "ok" };
  return aiApi.get<{ status: string }>("/ai/health");
}
