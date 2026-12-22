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
  candidate_email: string;
  applications: CandidateApplicationView[];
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
  return api.get<CandidateMagicSpace>(`/candidate/magic/${token}`);
}

export async function selectCandidateSlot(token: string, slotId: Id): Promise<void> {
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
  await api.post(`/candidate/magic/${token}/select-slot`, { slot_id: slotId });
}

export async function requestCandidateReschedule(
  token: string,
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
    constraint_text: constraintText,
  });
}
