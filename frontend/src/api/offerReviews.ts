// Aligned with origin/backend: grids are proposed on /requests and frozen automatically on DRH approval.
// Only GET /offers/{id}/grid and POST /offers/{id}/strategy/review exist on /offers.
import { api, ApiError, USE_MOCKS } from "./client";
import { delay, getActiveMockUser, mockDb, pushAudit, pushNotif } from "./mockStore";
import type { Grid, Id, Strategy } from "./types";

export async function getGrid(offerId: Id): Promise<Grid> {
  if (USE_MOCKS) {
    await delay(120);
    const offer = mockDb.offers.find((o) => o.id === offerId);
    if (!offer) throw new ApiError(404, "Offre introuvable");
    return {
      offer_id: offer.id,
      is_frozen: offer.grid_frozen_at !== null,
      grid_validated_by: offer.grid_validated_by,
      grid_frozen_at: offer.grid_frozen_at,
      criteria: offer.criteria,
    };
  }
  return api.get(`/offers/${offerId}/grid`);
}

export async function reviewStrategy(
  offerId: Id,
  decision: "APPROVED" | "REJECTED",
  comment?: string
): Promise<Strategy> {
  if (USE_MOCKS) {
    await delay(200);
    const offer = mockDb.offers.find((o) => o.id === offerId);
    if (!offer) throw new ApiError(404, "Offre introuvable");
    const user = getActiveMockUser();
    offer.strategy_status = decision;
    offer.strategy_validated_by = user.id;
    offer.strategy_drh_comment = comment ?? null;
    offer.status = decision === "APPROVED" ? "OPEN" : "DRAFT";
    pushNotif(
      "STRATEGY_REVIEWED",
      decision === "APPROVED" ? "Stratégie approuvée — offre ouverte" : "Ajustement stratégie demandé",
      comment ?? offer.current_version?.title ?? offer.id,
      "job_offer",
      offer.id
    );
    pushAudit(user, `STRATEGY_${decision}`, "job_offer", offer.id, {
      offer_id: offer.id,
      reason: comment ?? null,
    });
    return {
      offer_id: offer.id,
      channels: offer.strategy_channels,
      notes: offer.strategy_notes,
      status: decision,
      validated_by: user.id,
      drh_comment: comment ?? null,
    };
  }
  return api.post(`/offers/${offerId}/strategy/review`, { decision, comment });
}
