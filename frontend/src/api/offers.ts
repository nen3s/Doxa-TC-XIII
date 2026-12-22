import { api, ApiError, USE_MOCKS, withQuery } from "./client";
import type { OfferStatus, SearchChannel } from "./enums";
import { delay, enrichOffer, getActiveMockUser, mockDb, nextId, pushAudit, pushNotif } from "./mockStore";
import type { Id, JobOffer, JobOfferDetail, OfferVersion, Page, Strategy } from "./types";

export interface OfferFilters {
  status?: OfferStatus;
  department?: string;
  page?: number;
  size?: number;
}

export interface NewVersionInput {
  title: string;
  description: string;
  locations: string[];
  qualifications: string;
  conditions: string;
}

export async function listOffers(filters: OfferFilters = {}): Promise<Page<JobOffer>> {
  if (USE_MOCKS) {
    await delay(160);
    const user = getActiveMockUser();
    const filtered = mockDb.offers.filter((o) => {
      if (user.role === "OPERATIONAL_EVALUATOR" && o.status === "CLOSED") return false;
      if (filters.status && o.status !== filters.status) return false;
      if (filters.department && o.department !== filters.department) return false;
      return true;
    });
    const items = filtered.map(enrichOffer);
    return { items, total: items.length, page: filters.page ?? 1, size: filters.size ?? 20 };
  }
  return api.get(withQuery("/offers", { ...filters }));
}

export async function getOffer(id: Id): Promise<JobOfferDetail> {
  if (USE_MOCKS) {
    await delay(140);
    const offer = mockDb.offers.find((o) => o.id === id);
    if (!offer) throw new ApiError(404, "Offre introuvable");
    const user = getActiveMockUser();
    if (user.role === "OPERATIONAL_EVALUATOR" && offer.status === "CLOSED") {
      throw new ApiError(403, "Cette offre a été clôturée par le recruteur. Votre accès aux dossiers est révoqué.", "OFFER_CLOSED_ACCESS_REVOKED");
    }
    return { ...offer, ...enrichOffer(offer) };
  }
  return api.get(`/offers/${id}`);
}

export async function createOfferVersion(offerId: Id, data: NewVersionInput): Promise<OfferVersion> {
  if (USE_MOCKS) {
    await delay(200);
    const offer = mockDb.offers.find((o) => o.id === offerId);
    if (!offer) throw new ApiError(404, "Offre introuvable");
    if (offer.status === "CLOSED") throw new ApiError(403, "Offre clôturée.", "OFFER_CLOSED");
    const user = getActiveMockUser();
    const versionNumber = `v1.${offer.versions.length}`;
    const version: OfferVersion = {
      id: nextId("v"),
      offer_id: offer.id,
      version_number: versionNumber,
      ...data,
      is_frozen: offer.status === "OPEN",
      created_by: user.id,
      created_at: new Date().toISOString(),
    };
    offer.versions.push(version);
    offer.current_version = version;
    pushAudit(user, "OFFER_VERSION_CREATED", "job_offer_version", version.id, {
      offer_id: offer.id,
      offer_version: versionNumber,
    });
    return version;
  }
  return api.post(`/offers/${offerId}/versions`, data);
}

export async function submitStrategy(
  offerId: Id,
  channels: SearchChannel[],
  notes: string
): Promise<Strategy> {
  if (USE_MOCKS) {
    await delay(200);
    const offer = mockDb.offers.find((o) => o.id === offerId);
    if (!offer) throw new ApiError(404, "Offre introuvable");
    const user = getActiveMockUser();
    offer.strategy_channels = channels;
    offer.strategy_notes = notes;
    offer.strategy_status = "PROPOSED";
    offer.status = "STRATEGY_PENDING";
    pushNotif("STRATEGY_PROPOSED", "Stratégie à valider", `${offer.current_version?.title ?? offer.id} soumise à validation DRH.`, "job_offer", offer.id);
    pushAudit(user, "STRATEGY_PROPOSED", "job_offer", offer.id, { offer_id: offer.id });
    return {
      offer_id: offer.id,
      channels,
      notes,
      status: "PROPOSED",
      validated_by: null,
      drh_comment: null,
    };
  }
  return api.post(`/offers/${offerId}/strategy`, { channels, notes });
}

export async function closeOffer(offerId: Id, reason: string): Promise<JobOffer> {
  if (USE_MOCKS) {
    await delay(220);
    const user = getActiveMockUser();
    if (user.role !== "RECRUITER") {
      throw new ApiError(403, "Seul le Recruteur interne peut clôturer une offre.");
    }
    const offer = mockDb.offers.find((o) => o.id === offerId);
    if (!offer) throw new ApiError(404, "Offre introuvable");
    offer.status = "CLOSED";
    offer.closed_by = user.id;
    offer.closed_at = new Date().toISOString();
    pushAudit(user, "OFFER_CLOSED", "job_offer", offer.id, {
      offer_id: offer.id,
      offer_version: offer.current_version?.version_number,
      reason,
    });
    pushNotif("OFFER_CLOSED", "Offre clôturée — accès révoqué", `Les accès évaluateurs opérationnels pour « ${offer.current_version?.title} » ont été révoqués.`, "job_offer", offer.id);
    return enrichOffer(offer);
  }
  return api.post(`/offers/${offerId}/close`, { reason });
}
