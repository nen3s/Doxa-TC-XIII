// Public magic-link endpoints (no JWT, no AI widget ever exposed)
import { ApiError, publicApi, USE_MOCKS } from "./client";
import { delay, mockDb, pushNotif } from "./mockStore";
import type { CandidateInterviewOut, CandidateSpaceOut, Id } from "./types";

function mapCandidateStatus(status: string): CandidateSpaceOut["applications"][number]["status"] {
  if (status === "RECEIVED") return "RECEIVED";
  if (status === "REJECTED" || status === "FINAL_NOT_SELECTED") return "NOT_RETAINED";
  if (status === "FINAL_SELECTED") return "SELECTED";
  return "IN_PROGRESS";
}

export async function getCandidateSpace(token: string): Promise<CandidateSpaceOut> {
  if (USE_MOCKS) {
    await delay(200);
    if (token === "demo-purged" || token === "expired") {
      throw new ApiError(410, "Ce lien a expiré ou la candidature a été purgée (rétention 1 an dépassée).", "RESOURCE_PURGED");
    }
    const primaryAppId = mockDb.candidateMagicMap[token] ?? (token === "demo-sarah" ? "app-sarah-1" : null);
    if (!primaryAppId) {
      throw new ApiError(404, "Lien de suivi invalide ou expiré.");
    }
    const primary = mockDb.applications.find((a) => a.id === primaryAppId);
    if (!primary || primary.is_purged) {
      throw new ApiError(410, "Cette candidature a expiré (rétention 1 an dépassée).", "RESOURCE_PURGED");
    }
    // In mock mode we also demonstrate multi-offer Sarah (PRD F21)
    const related = mockDb.applications.filter(
      (a) => a.candidate.email === primary.candidate.email && !a.is_purged
    );
    return {
      full_name: primary.candidate.full_name,
      applications: related.map((app) => ({
        application_id: app.id,
        offer_title: app.offer_title ?? "Offre Doxa",
        status: mapCandidateStatus(app.status),
        interviews: mockDb.interviews
          .filter((iv) => iv.application_id === app.id && iv.status !== "RESCHEDULED")
          .map((iv) => ({
            id: iv.id,
            interview_type: iv.interview_type,
            location_or_link: iv.location_or_link,
            candidate_instructions: iv.candidate_instructions,
            status: iv.status,
            start_at: iv.start_at,
            end_at: iv.end_at,
            proposed_slots: iv.proposed_slots,
            replaces_previous: Boolean(iv.rescheduled_from_id),
          })),
        documents: mockDb.documents.filter((d) => d.application_id === app.id && !d.is_purged),
      })),
    };
  }
  return publicApi.get(`/candidate/magic/${token}`);
}

export async function selectCandidateSlot(
  token: string,
  interview_id: Id,
  slot_id: string
): Promise<CandidateInterviewOut> {
  if (USE_MOCKS) {
    await delay(240);
    if (mockDb.takenSlots.includes(slot_id)) {
      mockDb.takenSlots = mockDb.takenSlots.filter((s) => s !== slot_id);
      throw new ApiError(409, "Ce créneau vient d'être réservé — choisissez-en un autre.", "SLOT_UNAVAILABLE");
    }
    const iv = mockDb.interviews.find((i) => i.id === interview_id);
    if (!iv) throw new ApiError(404, "Entretien introuvable");
    const slot = iv.proposed_slots.find((s) => s.slot_id === slot_id);
    if (!slot) throw new ApiError(404, "Créneau introuvable");
    iv.start_at = slot.start_at;
    iv.end_at = slot.end_at;
    iv.status = "CONFIRMED";
    const app = mockDb.applications.find((a) => a.id === iv.application_id);
    if (app) app.status = "INTERVIEW_SCHEDULED";
    pushNotif("INTERVIEW_CONFIRMED", "Créneau confirmé par le candidat", `${iv.candidate_name} a confirmé son entretien.`, "interview", iv.id);
    return {
      id: iv.id,
      interview_type: iv.interview_type,
      location_or_link: iv.location_or_link,
      candidate_instructions: iv.candidate_instructions,
      status: iv.status,
      start_at: iv.start_at,
      end_at: iv.end_at,
      proposed_slots: iv.proposed_slots,
    };
  }
  return publicApi.post(`/candidate/magic/${token}/select-slot`, { interview_id, slot_id });
}

export async function requestCandidateReschedule(
  token: string,
  interview_id: Id,
  constraint_text: string
): Promise<CandidateInterviewOut> {
  if (USE_MOCKS) {
    await delay(220);
    const iv = mockDb.interviews.find((i) => i.id === interview_id);
    if (!iv) throw new ApiError(404, "Entretien introuvable");
    iv.status = "RESCHEDULE_REQUESTED";
    iv.candidate_constraint_text = constraint_text;
    pushNotif("RESCHEDULE_REQUESTED", "Report demandé par le candidat", `${iv.candidate_name} : ${constraint_text}`, "interview", iv.id);
    return {
      id: iv.id,
      interview_type: iv.interview_type,
      location_or_link: iv.location_or_link,
      candidate_instructions: iv.candidate_instructions,
      status: iv.status,
      start_at: iv.start_at,
      end_at: iv.end_at,
      proposed_slots: iv.proposed_slots,
    };
  }
  return publicApi.post(`/candidate/magic/${token}/request-reschedule`, { interview_id, constraint_text });
}
