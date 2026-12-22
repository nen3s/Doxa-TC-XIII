import { api, tokenStore, USE_MOCKS, withQuery } from "./client";
import type { InterviewStatus, InterviewType } from "./enums";
import type { Application, Id, Interview, JobOffer, Page } from "./types";

const isMockMode = () => USE_MOCKS || (tokenStore.get() ?? "").startsWith("mock:");

let mockInterviewsStore: Interview[] = [
  {
    id: "int-1",
    application_id: "app-1",
    offer_id: "off-1",
    offer_title: "Analyste Données Bancaires",
    candidate_name: "Sarah Boudiaf",
    interview_type: "TECHNICAL",
    start_at: "2026-12-23T10:00:00Z",
    end_at: "2026-12-23T11:00:00Z",
    proposed_slots: [],
    candidate_constraint_text: "Examen mardi, je préfère jeudi matin.",
    location_or_link: "Salle B2 / Visio Meet",
    candidate_instructions: "Préparer une présentation de 10 min d'un tableau de bord Power BI.",
    status: "RESCHEDULE_REQUESTED",
    rescheduled_from_id: null,
    evaluators: [
      { evaluator_id: "mock-operational_evaluator", assigned_skills: ["Power BI", "SQL"], status: "ASSIGNED" },
    ],
  },
  {
    id: "int-2",
    application_id: "app-3",
    offer_id: "off-1",
    offer_title: "Analyste Données Bancaires",
    candidate_name: "Amina Khelifi",
    interview_type: "HR",
    start_at: "2026-12-22T14:00:00Z",
    end_at: "2026-12-22T15:00:00Z",
    proposed_slots: [],
    candidate_constraint_text: null,
    location_or_link: "Bureau RH 1",
    candidate_instructions: "Apporter copie du diplôme.",
    status: "CANCELLED_EVALUATOR",
    rescheduled_from_id: null,
    evaluators: [
      { evaluator_id: "mock-operational_evaluator", assigned_skills: ["Analyse & rigueur"], status: "DECLINED" },
    ],
  },
];

export async function listInterviews(filters: {
  offer_id?: Id;
  status?: InterviewStatus;
} = {}): Promise<Interview[]> {
  if (isMockMode()) {
    return filters.status
      ? mockInterviewsStore.filter((i) => i.status === filters.status)
      : mockInterviewsStore;
  }
  // shortcut: 100 candidatures et 100 offres au plus pour afficher les noms, paginer au-delà.
  const [interviews, applications, offers] = await Promise.all([
    api.get<Interview[]>(withQuery("/interviews", { ...filters })),
    api.get<Page<Application>>(withQuery("/applications", { size: 100 })),
    api.get<Page<JobOffer>>(withQuery("/offers", { size: 100 })),
  ]);
  return interviews.map((interview) => {
    const application = applications.items.find((a) => a.id === interview.application_id);
    const offer = offers.items.find((o) => o.id === application?.offer_id);
    return {
      ...interview,
      candidate_name: application?.candidate.full_name,
      offer_id: application?.offer_id,
      offer_title: offer?.current_version?.title,
    };
  });
}

export async function createInterview(payload: {
  application_id: Id;
  interview_type: InterviewType;
  start_at: string;
  end_at: string;
  location_or_link: string;
  candidate_instructions: string;
  evaluator_ids: Id[];
  assigned_skills: string[];
}): Promise<Interview> {
  if (isMockMode()) {
    const created: Interview = {
      id: `int-${Date.now()}`,
      application_id: payload.application_id,
      offer_id: "off-1",
      candidate_name: "Sarah Boudiaf",
      interview_type: payload.interview_type,
      start_at: payload.start_at,
      end_at: payload.end_at,
      proposed_slots: [],
      candidate_constraint_text: null,
      location_or_link: payload.location_or_link,
      candidate_instructions: payload.candidate_instructions,
      status: "PROPOSED",
      rescheduled_from_id: null,
      evaluators: payload.evaluator_ids.map((id) => ({
        evaluator_id: id,
        assigned_skills: payload.assigned_skills,
        status: "ASSIGNED",
      })),
    };
    mockInterviewsStore = [created, ...mockInterviewsStore];
    return created;
  }
  return api.post<Interview>("/interviews", {
    application_id: payload.application_id,
    interview_type: payload.interview_type,
    start_at: payload.start_at,
    end_at: payload.end_at,
    location_or_link: payload.location_or_link,
    candidate_instructions: payload.candidate_instructions,
    assignments: payload.evaluator_ids.map((evaluator_id) => ({
      evaluator_id,
      assigned_skills: payload.assigned_skills,
    })),
  });
}

export async function rescheduleInterview(
  interviewId: Id,
  payload: { start_at: string; end_at: string; reason: string },
): Promise<Interview> {
  if (isMockMode()) {
    mockInterviewsStore = mockInterviewsStore.map((i) =>
      i.id === interviewId
        ? { ...i, start_at: payload.start_at, end_at: payload.end_at, status: "RESCHEDULED" }
        : i,
    );
    return mockInterviewsStore.find((i) => i.id === interviewId)!;
  }
  return api.patch<Interview>(`/interviews/${interviewId}/reschedule`, payload);
}

export async function markMyUnavailability(payload: {
  evaluator_id: Id;
  start_at: string;
  end_at: string;
  reason: string;
}): Promise<void> {
  if (isMockMode()) {
    mockInterviewsStore = mockInterviewsStore.map((i) =>
      i.status === "PROPOSED" || i.status === "CONFIRMED"
        ? { ...i, status: "CANCELLED_EVALUATOR" }
        : i,
    );
    return;
  }
  await api.post("/evaluators/unavailability", payload);
}
