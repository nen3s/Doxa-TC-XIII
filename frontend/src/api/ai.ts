// Connected to origin/ia-b endpoints (/ai/chat, /ai/rag/search, /ai/actions/{id}/confirm|cancel,
// /ai/draft-request, /ai/draft-offer, /ai/divergence-summary/{application_id}).
// Includes rich interactive mocks when VITE_USE_MOCKS=true.
import { aiApi, tokenStore, USE_MOCKS } from "./client";
import { delay, getActiveMockUser, mockDb, nextId, pushAudit, pushNotif } from "./mockStore";
import type { AIDivergenceSummary, AIDraftNeedResult, AIResponse, Id } from "./types";

function aiHeaders(): Record<string, string> {
  const token = tokenStore.get();
  return token && !token.startsWith("mock:") ? { Authorization: `Bearer ${token}` } : {};
}

export async function sendAiChat(payload: {
  session_id?: string;
  offer_id?: Id;
  message: string;
}): Promise<AIResponse> {
  if (USE_MOCKS) {
    await delay(550);
    const user = getActiveMockUser();
    const q = payload.message.toLowerCase();
    const sid = payload.session_id ?? nextId("sess");

    if (q.includes("power bi") || q.includes("banque") || q.includes("candidat") || q.includes("résume")) {
      return {
        session_id: sid,
        message:
          "J'ai analysé les dossiers autorisés de l'offre active. 2 candidats présentent une expérience professionnelle réelle Power BI en banque. 1 profil contient uniquement une formation courte (signalé en avertissement).",
        citations: [
          {
            document_id: "doc-amine-cv",
            application_id: "app-amine",
            candidate_name: "Amine Touati",
            filename: "CV_Amine_Touati_2026.pdf",
            section: "EXPÉRIENCE",
            page: 1,
            excerpt: "2022 – 2026 · Analyste BI Senior — Banque Maghreb Invest : 14 tableaux de bord Power BI réglementaires (bâlois, LCR).",
            warning: null,
          },
          {
            document_id: "doc-sarah-cv",
            application_id: "app-sarah-1",
            candidate_name: "Sarah Benmerabet",
            filename: "CV_Sarah_Benmerabet.pdf",
            section: "EXPÉRIENCE",
            page: 1,
            excerpt: "2023 – 2026 · Chargée BI — FinTech Algérie : tableaux de bord Power BI risque fraude & pipelines SQL.",
            warning: null,
          },
          {
            document_id: "doc-yacine-cv",
            application_id: "app-yacine",
            candidate_name: "Yacine Medjdoub",
            filename: "CV_Yacine_Medjdoub.pdf",
            section: "FORMATION COURTE",
            page: 1,
            excerpt: "Bootcamp Découverte Power BI (2 jours) — Avril 2026. Aucune expérience projet bancaire documentée.",
            warning: "Formation courte uniquement (2 jours) — aucune expérience projet bancaire.",
          },
        ],
      };
    }

    if (
      user.role === "INTERNAL_EVALUATOR" &&
      (q.includes("reprogram") || q.includes("mehdi") || q.includes("désist") || q.includes("organis") || q.includes("planifi"))
    ) {
      const actionId = nextId("act");
      const proposed: NonNullable<AIResponse["proposed_action"]> = {
        action_id: actionId,
        type: "RESCHEDULE_INTERVIEWS",
        summary: "Reprogrammer les entretiens impactés de Mehdi Rahmani et notifier les candidats par e-mail (magic link).",
        diff_rows: [
          {
            label: "Ryad Saidi (Test pratique)",
            before: "Annulé évaluateur · Mehdi R.",
            after: "Proposé Jeudi 10h00 / 14h30 · Samira Hadj",
          },
          {
            label: "Lina Cherif (Entretien technique)",
            before: "Présélectionnée (non planifiée)",
            after: "Proposé Vendredi 09h30 / 11h00 · Youssef Kaci",
          },
        ],
        payload: { interview_id: "iv-ryad", evaluator_id: "u-samira" },
        requires_confirmation: true,
      };
      mockDb.pendingActions[actionId] = proposed;
      return {
        session_id: sid,
        message:
          "J'ai vérifié les disponibilités et compétences compatibles. Voici ma proposition (mode simulation dry-run) — aucune modification n'a encore été effectuée :",
        proposed_action: proposed,
      };
    }

    if (q.includes("reprogram") || q.includes("planifi")) {
      return {
        session_id: sid,
        message:
          "La planification et la reprogrammation d'entretiens sont réservées exclusivement à l'Évaluateur interne (Coordinateur). Vous pouvez suivre l'état en lecture seule ou signaler une indisponibilité depuis votre agenda.",
      };
    }

    return {
      session_id: sid,
      message: `Assistance Doxa (${user.role}) — Je peux rechercher des preuves dans les CV autorisés, aider à structurer un besoin, synthétiser des divergences ou préparer un planning (avec confirmation humaine obligatoire avant toute écriture).`,
    };
  }
  void aiHeaders;
  return aiApi.post<AIResponse>("/ai/chat", payload);
}

export async function confirmAiAction(actionId: string): Promise<{ message: string }> {
  if (USE_MOCKS) {
    await delay(280);
    const action = mockDb.pendingActions[actionId];
    if (!action) throw new Error("Action expirée ou déjà traitée.");
    delete mockDb.pendingActions[actionId];
    const user = getActiveMockUser();
    const ryad = mockDb.interviews.find((iv) => iv.id === "iv-ryad");
    if (ryad) {
      ryad.status = "PROPOSED";
      const d = new Date();
      d.setDate(d.getDate() + 3);
      d.setHours(10, 0, 0, 0);
      const dEnd = new Date(d.getTime() + 3600_000);
      ryad.proposed_slots = [{ slot_id: nextId("slot"), start_at: d.toISOString(), end_at: dEnd.toISOString() }];
      ryad.evaluators = [
        {
          evaluator_id: "u-samira",
          evaluator_name: "Samira Hadj",
          assigned_skills: ["Bases de données", "SQL"],
          status: "ASSIGNED",
        },
      ];
    }
    pushAudit(user, "AI_SCHEDULING_COMMIT", "interview", "iv-ryad", {
      reason: `Action IA confirmée par ${user.full_name} : ${action.summary}`,
      meta: { assisted_by_ai: true },
    });
    pushNotif("AI_SCHEDULING_COMMIT", "Planning mis à jour (IA confirmée)", "Les entretiens ont été reprogrammés et les emails envoyés.", "interview", "iv-ryad");
    return { message: "Action confirmée et exécutée. Le calendrier et les notifications ont été mis à jour." };
  }
  return aiApi.post(`/ai/actions/${actionId}/confirm`);
}

export async function cancelAiAction(actionId: string): Promise<{ message: string }> {
  if (USE_MOCKS) {
    await delay(120);
    delete mockDb.pendingActions[actionId];
    return { message: "Proposition annulée. Aucune modification effectuée." };
  }
  return aiApi.post(`/ai/actions/${actionId}/cancel`);
}

export async function draftRequestWithAi(text: string): Promise<AIDraftNeedResult> {
  if (USE_MOCKS) {
    await delay(500);
    return {
      missions:
        text.length > 20
          ? `${text.trim()}\n• Concevoir des architectures robustes et documentées.\n• Collaborer avec les équipes produit et métier pour prioriser la valeur.\n• Garantir la qualité via tests automatisés et revues de code.`
          : "Concevoir, livrer et maintenir des fonctionnalités critiques en collaboration avec les équipes produit et métier, tout en assurant la qualité et la sécurité.",
      must_have_skills: ["Architecture applicative", "SQL avancé", "Tests automatisés"],
      learnable_skills: ["Observabilité OpenTelemetry", "Kubernetes"],
      suggested_criteria: [
        { label: "Maîtrise technique & architecture", category: "TECH", weight: 40, max_score: 20 },
        { label: "Compétences indispensables métier", category: "MUST_HAVE", weight: 30, max_score: 20 },
        { label: "Raisonnement & résolution de problèmes", category: "REASONING", weight: 15, max_score: 20 },
        { label: "Communication & collaboration", category: "SOFT", weight: 15, max_score: 20 },
      ],
    };
  }
  const res = await aiApi.post<AIResponse>("/ai/draft-request", { text });
  return JSON.parse(res.message) as AIDraftNeedResult;
}

export async function draftOfferWithAi(text: string): Promise<{
  title: string;
  description: string;
  qualifications: string;
  conditions: string;
}> {
  if (USE_MOCKS) {
    await delay(480);
    return {
      title: "Analyste Data Senior (BI Bancaire)",
      description: `Rejoignez Doxa pour accélérer nos programmes analytiques bancaires.\n\n${text}`,
      qualifications: "Bac+5 Data/Informatique, 3–5 ans d'expérience Power BI et SQL en secteur financier.",
      conditions: "CDI · Hybride 2 jours/semaine · Formation continue & mutuelle.",
    };
  }
  const res = await aiApi.post<AIResponse>("/ai/draft-offer", { text });
  return JSON.parse(res.message);
}

export async function getDivergenceSummary(
  applicationId: Id,
  rankingData: Record<string, unknown>,
  evaluatorComments: string,
  managerComments: string
): Promise<AIDivergenceSummary> {
  if (USE_MOCKS) {
    await delay(500);
    return {
      consensus_points: [
        "Bonne maîtrise métier du reporting bancaire et des fondamentaux SQL.",
        "Parcours cohérent avec les exigences de la fiche v1.1.",
      ],
      divergence_points: [
        "Écart de note de 4.8 pts entre Mehdi Rahmani (fortement favorable sur l'architecture BI) et Samira Hadj (réservée sur l'optimisation SQL complexe).",
        "Désaccord entre le score technique officiel (15.6/20) et l'avis Manager (réserve sur le pilotage des comités métier).",
      ],
      verification_points: [
        "Demander un cas pratique court sur l'optimisation de requêtes SQL volumineuses.",
        "Clarifier les attentes d'autonomie en comité direction lors d'un entretien Manager.",
      ],
      summary_text:
        "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent exclusivement des acteurs humains.",
    };
  }
  const res = await aiApi.post<AIResponse>(`/ai/divergence-summary/${applicationId}`, {
    ranking_data: rankingData,
    evaluator_comments: evaluatorComments,
    manager_comments: managerComments,
  });
  return {
    consensus_points: [],
    divergence_points: [],
    verification_points: [],
    summary_text: res.message,
  };
}
