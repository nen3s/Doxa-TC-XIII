import { api, ApiError, USE_MOCKS } from "./client";
import type { ApplicationStatus, InterviewStatus, InterviewType } from "./enums";
import type { Id, InterviewSlot } from "./types";

export interface CandidateApplicationView {
  application_id: Id;
  offer_title: string;
  status: ApplicationStatus;
  interview?: {
    id: Id;
    interview_type: InterviewType;
    status: InterviewStatus;
    confirmed_slot: InterviewSlot | null;
    proposed_slots: InterviewSlot[];
    location_or_link: string | null;
    instructions: string | null;
    is_rescheduled: boolean;
  } | null;
}

export interface CandidateMagicSpace {
  candidate_name: string;
  candidate_email?: string;
  applications: CandidateApplicationView[];
}

/** Réponse réelle du Backend : statuts simplifiés, entretiens du plus récent au plus ancien. */
interface CandidateSpaceOut {
  full_name: string;
  applications: Array<{
    application_id: Id;
    offer_title: string;
    status: "RECEIVED" | "IN_PROGRESS" | "NOT_RETAINED" | "SELECTED";
    interviews: Array<{
      id: Id;
      interview_type: InterviewType;
      location_or_link: string;
      candidate_instructions: string;
      status: InterviewStatus;
      start_at: string | null;
      end_at: string | null;
      proposed_slots: InterviewSlot[];
    }>;
  }>;
}

function toView(app: CandidateSpaceOut["applications"][number]): CandidateApplicationView {
  const [current, ...previous] = app.interviews;
  const status = {
    RECEIVED: "RECEIVED",
    IN_PROGRESS: current ? "INTERVIEW_SCHEDULED" : "PRESELECTED",
    NOT_RETAINED: "FINAL_NOT_SELECTED",
    SELECTED: "FINAL_SELECTED",
  }[app.status] as ApplicationStatus;
  const confirmed = current?.status === "CONFIRMED" || current?.status === "COMPLETED";
  return {
    application_id: app.application_id,
    offer_title: app.offer_title,
    status,
    interview: current && {
      id: current.id,
      interview_type: current.interview_type,
      status: current.status,
      confirmed_slot:
        confirmed && current.start_at && current.end_at
          ? { slot_id: "confirmed", start_at: current.start_at, end_at: current.end_at }
          : null,
      proposed_slots: current.status === "PROPOSED" ? current.proposed_slots : [],
      location_or_link: current.location_or_link,
      instructions: current.candidate_instructions,
      is_rescheduled: previous.some(
        (i) => i.status === "RESCHEDULED" || i.status === "CANCELLED_EVALUATOR",
      ),
    },
  };
}

let mockCandidateStore: CandidateMagicSpace = {
  candidate_name: "Sarah Boudiaf",
  candidate_email: "sarah.b@mail.dz",
  applications: [
    {
      application_id: "app-1",
      offer_title: "Analyste Données Bancaires",
      status: "INTERVIEW_SCHEDULED",
      interview: {
        id: "int-1",
        interview_type: "TECHNICAL",
        status: "RESCHEDULED",
        confirmed_slot: null,
        proposed_slots: [
          { slot_id: "s1", start_at: "2026-12-24T09:00:00Z", end_at: "2026-12-24T10:00:00Z" },
          { slot_id: "s2", start_at: "2026-12-24T14:30:00Z", end_at: "2026-12-24T15:30:00Z" },
          { slot_id: "s3", start_at: "2026-12-25T09:30:00Z", end_at: "2026-12-25T10:30:00Z" },
        ],
        location_or_link: "Visio Google Meet (lien envoyé après confirmation)",
        instructions: "Préparez une courte présentation de votre dernier projet Power BI.",
        is_rescheduled: true,
      },
    },
    {
      application_id: "app-sarah-2",
      offer_title: "Chargé de Reporting Financier",
      status: "RECEIVED",
      interview: null,
    },
  ],
};

export async function getCandidateMagicSpace(token: string): Promise<CandidateMagicSpace> {
  if (token === "expired") {
    throw new ApiError(410, "Lien expiré ou candidature purgée (rétention 1 an).");
  }
  if (USE_MOCKS || token === "demo-token") {
    return mockCandidateStore;
  }
  const space = await api.get<CandidateSpaceOut>(`/candidate/magic/${token}`);
  return { candidate_name: space.full_name, applications: space.applications.map(toView) };
}

export async function selectCandidateSlot(
  token: string,
  interviewId: Id,
  slotId: Id,
): Promise<void> {
  if (USE_MOCKS || token === "demo-token") {
    const first = mockCandidateStore.applications[0];
    const chosen = first.interview?.proposed_slots.find((s) => s.slot_id === slotId) ?? null;
    if (first.interview && chosen) {
      mockCandidateStore = {
        ...mockCandidateStore,
        applications: mockCandidateStore.applications.map((app, idx) =>
          idx === 0 && app.interview
            ? {
                ...app,
                interview: {
                  ...app.interview,
                  status: "CONFIRMED",
                  confirmed_slot: chosen,
                  proposed_slots: [],
                },
              }
            : app,
        ),
      };
    }
    return;
  }
  await api.post(`/candidate/magic/${token}/select-slot`, {
    interview_id: interviewId,
    slot_id: slotId,
  });
}

export async function requestCandidateReschedule(
  token: string,
  interviewId: Id,
  constraintText: string,
): Promise<void> {
  if (USE_MOCKS || token === "demo-token") {
    mockCandidateStore = {
      ...mockCandidateStore,
      applications: mockCandidateStore.applications.map((app, idx) =>
        idx === 0 && app.interview
          ? {
              ...app,
              interview: { ...app.interview, status: "RESCHEDULE_REQUESTED" },
            }
          : app,
      ),
    };
    return;
  }
  await api.post(`/candidate/magic/${token}/request-reschedule`, {
    interview_id: interviewId,
    constraint_text: constraintText,
  });
}
