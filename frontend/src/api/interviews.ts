import { api, ApiError, USE_MOCKS, withQuery } from "./client";
import type { InterviewStatus, InterviewType } from "./enums";
import { ALL_MOCK_USERS, delay, getActiveMockUser, mockDb, nextId, pushAudit, pushNotif } from "./mockStore";
import type { Id, Interview } from "./types";

export interface InterviewFilters {
  offer_id?: Id;
  evaluator_id?: Id;
  status?: InterviewStatus;
  from?: string;
  to?: string;
}

export interface CreateInterviewInput {
  application_id: Id;
  interview_type: InterviewType;
  evaluator_assignments: Array<{ evaluator_id: Id; assigned_skills: string[] }>;
  proposed_slots: Array<{ start_at: string; end_at: string }>;
  location_or_link: string;
  candidate_instructions: string;
}

export interface RescheduleInterviewInput {
  proposed_slots: Array<{ start_at: string; end_at: string }>;
  location_or_link: string;
  candidate_instructions: string;
  reason: string;
}

export interface UnavailabilityInput {
  evaluator_id: Id;
  start_at: string;
  end_at: string;
  reason: string;
}

export async function listInterviews(filters: InterviewFilters = {}): Promise<Interview[]> {
  if (USE_MOCKS) {
    await delay(150);
    const user = getActiveMockUser();
    return mockDb.interviews.filter((iv) => {
      const app = mockDb.applications.find((a) => a.id === iv.application_id);
      if (app?.is_purged) return false;
      if (user.role === "OPERATIONAL_EVALUATOR") {
        const offer = mockDb.offers.find((o) => o.id === iv.offer_id);
        if (offer?.status === "CLOSED") return false;
        if (!iv.evaluators.some((e) => e.evaluator_id === user.id)) return false;
      }
      if (filters.offer_id && iv.offer_id !== filters.offer_id) return false;
      if (filters.evaluator_id && !iv.evaluators.some((e) => e.evaluator_id === filters.evaluator_id)) return false;
      if (filters.status && iv.status !== filters.status) return false;
      return true;
    });
  }
  return api.get(withQuery("/interviews", { ...filters }));
}

export async function createInterview(data: CreateInterviewInput): Promise<Interview> {
  if (USE_MOCKS) {
    await delay(220);
    const app = mockDb.applications.find((a) => a.id === data.application_id);
    if (!app) throw new ApiError(404, "Candidature introuvable");
    const offer = mockDb.offers.find((o) => o.id === app.offer_id);
    const user = getActiveMockUser();
    const ivId = nextId("iv");
    const iv: Interview = {
      id: ivId,
      application_id: app.id,
      offer_id: app.offer_id,
      offer_title: offer?.current_version?.title,
      candidate_name: app.candidate.full_name,
      offer_version_id: offer?.current_version?.id ?? "v-1-0",
      interview_type: data.interview_type,
      status: "PROPOSED",
      start_at: null,
      end_at: null,
      proposed_slots: data.proposed_slots.map((s) => ({ slot_id: nextId("slot"), ...s })),
      candidate_constraint_text: null,
      location_or_link: data.location_or_link,
      candidate_instructions: data.candidate_instructions,
      rescheduled_from_id: null,
      evaluators: data.evaluator_assignments.map((a) => ({
        evaluator_id: a.evaluator_id,
        evaluator_name: ALL_MOCK_USERS.find((u) => u.id === a.evaluator_id)?.full_name ?? "Évaluateur",
        assigned_skills: a.assigned_skills,
        status: "ASSIGNED",
      })),
    };
    mockDb.interviews.unshift(iv);
    app.status = "INTERVIEW_SCHEDULED";
    for (const assign of iv.evaluators) {
      mockDb.evaluations.push({
        id: nextId("ev"),
        interview_id: iv.id,
        evaluator_id: assign.evaluator_id,
        evaluator_name: assign.evaluator_name,
        offer_version_id: iv.offer_version_id,
        assigned_skills: assign.assigned_skills,
        status: "ASSIGNED",
        ai_suggested_questions: [
          {
            skill: assign.assigned_skills[0] ?? "Technique",
            question: `Décrivez une réalisation concrète démontrant votre maîtrise de ${assign.assigned_skills[0] ?? "ce domaine"}.`,
            what_to_look_for: "Impact mesurable, autonomie et clarté technique.",
          },
        ],
        overall_comment: null,
        recommendation: null,
        submitted_at: null,
        scores: [],
      });
    }
    pushNotif("INTERVIEW_PROPOSED", "Entretien proposé", `${iv.evaluators.length} évaluateur(s) assigné(s) pour ${app.candidate.full_name}. Email magic link envoyé.`, "interview", iv.id);
    pushAudit(user, "INTERVIEW_CREATED", "interview", iv.id, { offer_id: app.offer_id, application_id: app.id });
    return iv;
  }
  return api.post("/interviews", data);
}

export async function rescheduleInterview(id: Id, data: RescheduleInterviewInput): Promise<Interview> {
  if (USE_MOCKS) {
    await delay(220);
    const oldIv = mockDb.interviews.find((iv) => iv.id === id);
    if (!oldIv) throw new ApiError(404, "Entretien introuvable");
    const user = getActiveMockUser();
    oldIv.status = "RESCHEDULED";
    const newIv: Interview = {
      ...oldIv,
      id: nextId("iv"),
      status: "PROPOSED",
      start_at: null,
      end_at: null,
      proposed_slots: data.proposed_slots.map((s) => ({ slot_id: nextId("slot"), ...s })),
      location_or_link: data.location_or_link,
      candidate_instructions: data.candidate_instructions,
      rescheduled_from_id: oldIv.id,
      evaluators: oldIv.evaluators.map((e) => ({ ...e, status: "ASSIGNED" })),
    };
    mockDb.interviews.unshift(newIv);
    pushNotif("INTERVIEW_RESCHEDULED", "Entretien reprogrammé", `Ancien créneau annulé (${data.reason}). Nouveaux créneaux envoyés à ${oldIv.candidate_name}.`, "interview", newIv.id);
    pushAudit(user, "INTERVIEW_RESCHEDULED", "interview", newIv.id, {
      offer_id: oldIv.offer_id ?? null,
      application_id: oldIv.application_id,
      reason: data.reason,
    });
    return newIv;
  }
  return api.patch(`/interviews/${id}/reschedule`, data);
}

export async function reportUnavailability(data: UnavailabilityInput): Promise<{ cancelled_interview_ids: Id[] }> {
  if (USE_MOCKS) {
    await delay(200);
    const user = getActiveMockUser();
    const start = new Date(data.start_at).getTime();
    const end = new Date(data.end_at).getTime();
    const cancelled: Id[] = [];
    for (const iv of mockDb.interviews) {
      const assigned = iv.evaluators.some((e) => e.evaluator_id === data.evaluator_id);
      if (!assigned || !["PROPOSED", "CONFIRMED"].includes(iv.status)) continue;
      const ivTime = iv.start_at ? new Date(iv.start_at).getTime() : null;
      if (ivTime === null || (ivTime >= start && ivTime <= end)) {
        iv.status = "CANCELLED_EVALUATOR";
        const targetEval = iv.evaluators.find((e) => e.evaluator_id === data.evaluator_id);
        if (targetEval) targetEval.status = "DECLINED";
        cancelled.push(iv.id);
      }
    }
    pushNotif(
      "INTERVIEW_CANCELLED_EVALUATOR",
      "Indisponibilité signalée",
      `${cancelled.length} entretien(s) basculé(s) en CANCELLED_EVALUATOR — motif : ${data.reason}`,
      "availability",
      data.evaluator_id
    );
    pushAudit(user, "EVALUATOR_UNAVAILABILITY", "availability_slot", data.evaluator_id, { reason: data.reason });
    return { cancelled_interview_ids: cancelled };
  }
  return api.post("/evaluators/unavailability", data);
}
