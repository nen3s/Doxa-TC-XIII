import { api, USE_MOCKS, withQuery } from "./client";
import type { RequestStatus } from "./enums";
import { mockPage, mockRequest } from "./mocks";
import type { Id, NewRequest, Page, RecruitmentRequest, RequestPatch } from "./types";

export type ReviewDecision = "APPROVED" | "NEEDS_CLARIFICATION" | "REFUSED";

export interface RequestFilters {
  status?: RequestStatus;
  department_id?: Id;
  page?: number;
  size?: number;
}

export async function listRequests(filters: RequestFilters = {}): Promise<Page<RecruitmentRequest>> {
  if (USE_MOCKS) return mockPage([mockRequest]);
  return api.get(withQuery("/requests", { ...filters }));
}

export async function getRequest(id: Id): Promise<RecruitmentRequest> {
  if (USE_MOCKS) return mockRequest;
  return api.get(`/requests/${id}`);
}

// Add `submit: true` to create and submit in one call
export async function createRequest(data: NewRequest): Promise<RecruitmentRequest> {
  if (USE_MOCKS) return { ...mockRequest, status: data.submit ? "SUBMITTED" : "DRAFT" };
  return api.post("/requests", data);
}

export async function updateRequest(id: Id, data: RequestPatch): Promise<RecruitmentRequest> {
  if (USE_MOCKS) return mockRequest;
  return api.patch(`/requests/${id}`, data);
}

export async function submitRequest(id: Id): Promise<RecruitmentRequest> {
  return updateRequest(id, { submit: true });
}

export async function reviewRequest(id: Id, decision: ReviewDecision, comment?: string): Promise<RecruitmentRequest> {
  if (USE_MOCKS) return { ...mockRequest, status: decision, drh_comment: comment ?? null };
  return api.post(`/requests/${id}/review`, { decision, comment });
}
