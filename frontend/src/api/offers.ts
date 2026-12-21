import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import type { OfferStatus, SearchChannel } from "./enums";
import { mockPage } from "./mocks";
import type { Id, JobOffer, OfferVersion, Page } from "./types";

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

let mockOffersStore: JobOffer[] = [
  {
    id: "off-1",
    request_id: "req-2",
    recruiter_id: "mock-recruiter",
    status: "OPEN",
    current_version: {
      id: "ver-1",
      offer_id: "off-1",
      version_number: "v1.0",
      title: "Analyste Données Bancaires",
      description: "Concevoir des tableaux de bord Power BI et fiabiliser les indicateurs de risque.",
      locations: ["Alger"],
      qualifications: "Bac+5 Data / Finance, 2+ ans Power BI & SQL en contexte bancaire.",
      conditions: "CDI · Temps plein · Hybride",
      is_frozen: true,
      created_by: "mock-recruiter",
      created_at: "2026-12-18T14:30:00Z",
    },
    strategy_channels: ["INTERNAL", "JOBBOARD", "NETWORK"],
    strategy_status: "APPROVED",
    criteria: [
      { id: "c1", label: "Expérience Power BI & SQL", category: "TECH", weight: 50, max_score: 20 },
      { id: "c2", label: "Analyse & rigueur", category: "REASONING", weight: 30, max_score: 20 },
      { id: "c3", label: "Restitution métier", category: "SOFT", weight: 20, max_score: 20 },
    ],
    closed_by: null,
    closed_at: null,
    created_at: "2026-12-18T14:00:00Z",
  },
  {
    id: "off-2",
    request_id: "req-1",
    recruiter_id: "mock-recruiter",
    status: "DRAFT",
    current_version: {
      id: "ver-2",
      offer_id: "off-2",
      version_number: "v1.0",
      title: "Chargé de comptes B2B",
      description: "Développer le portefeuille clients Ouest.",
      locations: ["Oran", "Tlemcen"],
      qualifications: "Expérience B2B, Français courant.",
      conditions: "CDI · Déplacements régionaux",
      is_frozen: false,
      created_by: "mock-recruiter",
      created_at: "2026-12-20T10:00:00Z",
    },
    strategy_channels: ["INTERNAL"],
    strategy_status: "PROPOSED",
    criteria: [],
    closed_by: null,
    closed_at: null,
    created_at: "2026-12-20T10:00:00Z",
  },
];

export async function listOffers(status?: OfferStatus): Promise<Page<JobOffer>> {
  if (isMockMode()) {
    const items = status ? mockOffersStore.filter((o) => o.status === status) : mockOffersStore;
    return mockPage(items);
  }
  return api.get<Page<JobOffer>>(withQuery("/offers", { status }));
}

export async function createOfferVersion(
  offerId: Id,
  payload: {
    title: string;
    description: string;
    locations: string[];
    qualifications: string;
    conditions: string;
  },
): Promise<OfferVersion> {
  if (isMockMode()) {
    const version: OfferVersion = {
      id: `ver-${Date.now()}`,
      offer_id: offerId,
      version_number: "v1.1",
      ...payload,
      is_frozen: false,
      created_by: "mock-recruiter",
      created_at: new Date().toISOString(),
    };
    mockOffersStore = mockOffersStore.map((o) =>
      o.id === offerId ? { ...o, current_version: version } : o,
    );
    return version;
  }
  return api.post<OfferVersion>(`/offers/${offerId}/versions`, payload);
}

export async function submitStrategy(
  offerId: Id,
  channels: SearchChannel[],
  notes: string,
): Promise<void> {
  if (isMockMode()) {
    mockOffersStore = mockOffersStore.map((o) =>
      o.id === offerId
        ? { ...o, strategy_channels: channels, strategy_status: "PROPOSED", status: "STRATEGY_PENDING" }
        : o,
    );
    return;
  }
  await api.post(`/offers/${offerId}/strategy`, { channels, notes });
}

export async function closeOffer(offerId: Id, reason: string): Promise<JobOffer> {
  if (isMockMode()) {
    mockOffersStore = mockOffersStore.map((o) =>
      o.id === offerId
        ? { ...o, status: "CLOSED", closed_by: "mock-recruiter", closed_at: new Date().toISOString() }
        : o,
    );
    return mockOffersStore.find((o) => o.id === offerId)!;
  }
  return api.post<JobOffer>(`/offers/${offerId}/close`, { reason });
}
