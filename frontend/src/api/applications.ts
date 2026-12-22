import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import type { ApplicationStatus } from "./enums";
import { mockPage } from "./mocks";
import type { Application, Id, Page, RankingOut } from "./types";

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

export interface MockApplicationItem extends Application {
  cvExcerpt: string;
  ragHighlight?: string;
  ragWarning?: string;
  multiOfferCount?: number;
  officialScore?: number;
}

let mockAppsStore: MockApplicationItem[] = [
  {
    id: "app-1",
    offer_id: "off-1",
    candidate: { id: "cand-1", email: "sarah.b@mail.dz", full_name: "Sarah Boudiaf", phone: "0550112233" },
    status: "PRESELECTED",
    preselection_reason: "2 ans d'expérience projet Power BI en banque.",
    manager_opinion: "Favorable",
    manager_stance: "FAVORABLE",
    evaluated_at: null,
    retention_expires_at: null,
    is_purged: false,
    created_at: "2026-12-19T08:00:00Z",
    cvExcerpt:
      "2023–2025 : Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power BI de suivi du risque crédit et requêtage SQL avancé.",
    ragHighlight: "Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power BI",
    multiOfferCount: 2,
    officialScore: 17.4,
  },
  {
    id: "app-2",
    offer_id: "off-1",
    candidate: { id: "cand-2", email: "karim.m@mail.dz", full_name: "Karim Mansouri", phone: "0550445566" },
    status: "RECEIVED",
    preselection_reason: null,
    manager_opinion: null,
    manager_stance: null,
    evaluated_at: null,
    retention_expires_at: null,
    is_purged: false,
    created_at: "2026-12-19T09:15:00Z",
    cvExcerpt:
      "2024 : Formation intensive Power BI (2 jours). 2022–2025 : Développeur SQL junior dans une PME commerciale.",
    ragHighlight: "Formation intensive Power BI (2 jours)",
    ragWarning: "Formation courte uniquement (2 jours) — pas de projet bancaire",
    multiOfferCount: 1,
  },
  {
    id: "app-3",
    offer_id: "off-1",
    candidate: { id: "cand-3", email: "amina.k@mail.dz", full_name: "Amina Khelifi", phone: "0550778899" },
    status: "EVALUATED",
    preselection_reason: "Profil solide SQL & gouvernance de données.",
    manager_opinion: null,
    manager_stance: null,
    evaluated_at: "2026-12-20T15:00:00Z",
    retention_expires_at: "2027-12-20T15:00:00Z",
    is_purged: false,
    created_at: "2026-12-19T10:00:00Z",
    cvExcerpt:
      "2021–2025 : Data Analyst — Assurance & Banque. Pilotage qualité de données SQL, reporting réglementaire Power BI.",
    ragHighlight: "Data Analyst — Assurance & Banque",
    multiOfferCount: 1,
    officialScore: 16.2,
  },
];

export async function listOfferApplications(
  offerId: Id,
  filters: { status?: ApplicationStatus; q?: string } = {},
): Promise<Page<MockApplicationItem>> {
  if (isMockMode()) {
    let items = mockAppsStore.filter((a) => a.offer_id === offerId);
    if (filters.status) items = items.filter((a) => a.status === filters.status);
    if (filters.q) {
      const q = filters.q.toLowerCase();
      items = items.filter((a) => a.candidate.full_name.toLowerCase().includes(q));
    }
    return mockPage(items);
  }
  const [page, ranking] = await Promise.all([
    api.get<Page<MockApplicationItem>>(
      withQuery(`/offers/${offerId}/applications`, { ...filters, size: 100 }),
    ),
    api.get<RankingOut>(`/offers/${offerId}/ranking`),
  ]);
  const scores = new Map(ranking.candidates.map((c) => [c.application_id, c.official_score]));
  return {
    ...page,
    items: page.items.map((a) => ({ ...a, officialScore: scores.get(a.id) ?? undefined })),
  };
}

export async function preselectApplication(
  applicationId: Id,
  decision: "PRESELECTED" | "REJECTED",
  reason: string,
  askManager = false,
): Promise<void> {
  if (isMockMode()) {
    mockAppsStore = mockAppsStore.map((a) =>
      a.id === applicationId
        ? {
            ...a,
            status: decision,
            preselection_reason: reason,
            manager_opinion: askManager ? "Avis demandé au Manager" : a.manager_opinion,
          }
        : a,
    );
    return;
  }
  await api.post(`/applications/${applicationId}/preselect`, {
    decision,
    reason,
    ask_manager: askManager,
  });
}

export async function transmitToDrh(applicationId: Id): Promise<void> {
  if (isMockMode()) return;
  await api.post(`/applications/${applicationId}/transmit-to-drh`);
}

export async function reportEvaluatorUnavailability(payload: {
  evaluator_id: Id;
  start_at: string;
  end_at: string;
  reason: string;
}): Promise<void> {
  if (isMockMode()) return;
  await api.post("/evaluators/unavailability", payload);
}
