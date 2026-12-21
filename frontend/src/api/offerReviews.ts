// Manager and DRH actions on an offer: evaluation grid and strategy
import { api, USE_MOCKS } from "./client";
import type { Criterion, Grid, Id, Strategy } from "./types";

const mockGrid: Grid = {
  id: "g1", offer_version_id: "v1", status: "PROPOSED", proposed_by: "u1",
  validated_by: null, frozen_at: null, rejected_at: null, drh_comment: null, criteria: [],
};

const mockStrategy: Strategy = {
  id: "s1", offer_id: "o1", channels: ["INTERNAL"], notes: null,
  status: "PROPOSED", validated_by: null, drh_comment: null,
};

export async function getGrid(offerId: Id): Promise<Grid> {
  if (USE_MOCKS) return mockGrid;
  return api.get(`/offers/${offerId}/grid`);
}

// Weights are whole numbers and must add up to 100
export async function proposeGrid(offerId: Id, criteria: Criterion[]): Promise<Grid> {
  if (USE_MOCKS) return mockGrid;
  return api.post(`/offers/${offerId}/grid/propose`, { criteria });
}

export async function freezeGrid(offerId: Id): Promise<Grid> {
  if (USE_MOCKS) return { ...mockGrid, status: "FROZEN" };
  return api.post(`/offers/${offerId}/grid/freeze`);
}

export async function rejectGrid(offerId: Id, comment: string): Promise<Grid> {
  if (USE_MOCKS) return { ...mockGrid, drh_comment: comment };
  return api.post(`/offers/${offerId}/grid/reject`, { comment });
}

export async function reviewStrategy(offerId: Id, decision: "APPROVED" | "REJECTED", comment?: string): Promise<Strategy> {
  if (USE_MOCKS) return { ...mockStrategy, status: decision, drh_comment: comment ?? null };
  return api.post(`/offers/${offerId}/strategy/review`, { decision, comment });
}
