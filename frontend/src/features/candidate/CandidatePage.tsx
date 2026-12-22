import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  Flag,
  Info,
  Layers,
  Link2Off,
  MapPin,
} from "lucide-react";
import { useParams } from "react-router-dom";
import {
  getCandidateMagicSpace,
  requestCandidateReschedule,
  selectCandidateSlot,
} from "@/api/candidate";
import { ApiError } from "@/api/client";
import type { ApplicationStatus } from "@/api/enums";
import { ErrorState, LoadingState } from "@/components/StateViews";
import { INTERVIEW_TYPE_LABELS, StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";

const CANDIDATE_STEPS = ["Reçue", "En cours d'examen", "Entretien", "Décision"];

function stepIndexForStatus(status: ApplicationStatus): number {
  if (status === "RECEIVED") return 1;
  if (status === "PRESELECTED" || status === "REJECTED") return 2;
  if (
    status === "INTERVIEW_SCHEDULED" ||
    status === "EVALUATED" ||
    status === "COMPLEMENT_REQUESTED"
  ) {
    return 3;
  }
  return 4;
}

export function CandidatePage() {
  const { token = "demo-token" } = useParams();
  const queryClient = useQueryClient();
  const [selectedSlotId, setSelectedSlotId] = useState<string | null>(null);
  const [rescheduleOpen, setRescheduleOpen] = useState(false);
  const [constraintText, setConstraintText] = useState("");
  const [slotError, setSlotError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const spaceQuery = useQuery({
    queryKey: ["candidate-magic", token],
    queryFn: () => getCandidateMagicSpace(token),
    retry: false,
  });

  const selectSlotMutation = useMutation({
    mutationFn: ({ interviewId, slotId }: { interviewId: string; slotId: string }) =>
      selectCandidateSlot(token, interviewId, slotId),
    onSuccess: () => {
      setSlotError(null);
      queryClient.invalidateQueries({ queryKey: ["candidate-magic", token] });
      setBanner("Créneau confirmé ! Un e-mail récapitulatif vous a été envoyé.");
    },
    onError: (err) => {
      if (err instanceof ApiError && err.status === 409) {
        setSlotError("Ce créneau vient d'être réservé entre-temps — choisissez-en un autre.");
        queryClient.invalidateQueries({ queryKey: ["candidate-magic", token] });
      } else {
        setSlotError("Impossible de réserver ce créneau. Veuillez réessayer.");
      }
    },
  });

  const rescheduleMutation = useMutation({
    mutationFn: (interviewId: string) =>
      requestCandidateReschedule(token, interviewId, constraintText.trim()),
    onSuccess: () => {
      setRescheduleOpen(false);
      setConstraintText("");
      queryClient.invalidateQueries({ queryKey: ["candidate-magic", token] });
      setBanner("Votre contrainte a été transmise à l'équipe de recrutement.");
    },
    onError: () => setSlotError("Votre demande n'a pas pu être envoyée. Veuillez réessayer."),
  });

  if (spaceQuery.isLoading) {
    return (
      <div className="min-h-screen bg-[#f7f9fb] p-4">
        <div className="mx-auto max-w-md pt-10">
          <LoadingState label="Chargement de votre espace candidat..." />
        </div>
      </div>
    );
  }

  if (spaceQuery.error instanceof ApiError && spaceQuery.error.status === 410) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f7f9fb] p-4">
        <div className="w-full max-w-md rounded-2xl border border-red-200 bg-white p-6 text-center shadow-xs">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-red-50 text-red-600">
            <Link2Off className="h-5 w-5" />
          </div>
          <h1 className="text-lg font-semibold text-red-700">Lien expiré ou invalide</h1>
          <p className="mt-1 text-xs leading-relaxed text-[#5b6b7a]">
            Ce lien personnel n&apos;est plus actif ou a été remplacé par une invitation plus
            récente.
          </p>
        </div>
      </div>
    );
  }

  if (spaceQuery.isError || !spaceQuery.data) {
    return (
      <div className="min-h-screen bg-[#f7f9fb] p-4">
        <div className="mx-auto max-w-md pt-10">
          <ErrorState
            message="Ce lien de suivi est invalide ou a expiré."
            onRetry={() => spaceQuery.refetch()}
          />
        </div>
      </div>
    );
  }

  const data = spaceQuery.data;

  return (
    <div className="min-h-screen bg-[#f7f9fb] pb-12 text-[#0d2b45]">
      {/* Minimal mobile-first header (Figma 124:233) */}
      <header className="border-b border-[#e2e8f0] bg-white px-4 py-3">
        <div className="mx-auto flex max-w-md items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#6ba7a0] text-[#0d2b45]">
              <Layers className="h-4 w-4" />
            </div>
            <span className="text-base font-semibold tracking-tight text-[#0d2b45] lowercase">
              doxa
            </span>
          </div>
          <span className="rounded-full border border-[#e2e8f0] bg-[#f7f9fb] px-2.5 py-0.5 font-mono text-[11px] text-[#5b6b7a]">
            Espace candidat
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-md space-y-4 px-4 pt-5">
        {banner && (
          <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs font-medium text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{banner}</span>
          </div>
        )}

        {slotError && (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-3.5 text-xs font-medium text-red-900">
            {slotError}
          </div>
        )}

        {data.applications.map((app) => {
          const currentStep = stepIndexForStatus(app.status);
          const slots = app.interview?.proposed_slots ?? [];
          const activeSlotId = selectedSlotId;

          return (
            <div key={app.application_id} className="space-y-3">
              {/* Offer & candidate header card */}
              <Card className="rounded-2xl border-[#e2e8f0] bg-white shadow-xs">
                <CardContent className="space-y-1.5 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                      SUIVI DE CANDIDATURE
                    </span>
                    <StatusBadge status={app.status} />
                  </div>
                  <h2 className="text-xl font-semibold text-[#0d2b45]">{app.offer_title}</h2>
                  <p className="text-xs text-[#5b6b7a]">
                    {[data.candidate_name, data.candidate_email].filter(Boolean).join(" · ")}
                  </p>
                </CardContent>
              </Card>

              {/* 4-step timeline card */}
              <Card className="rounded-2xl border-[#e2e8f0] bg-white shadow-xs">
                <CardContent className="space-y-3 p-4">
                  <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                    AVANCEMENT
                  </p>
                  <ol className="grid grid-cols-4 gap-2 text-center">
                    {CANDIDATE_STEPS.map((label, idx) => {
                      const step = idx + 1;
                      const done = step < currentStep;
                      const active = step === currentStep;
                      return (
                        <li key={label} className="flex flex-col items-center gap-1.5">
                          <span
                            className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold ${
                              done
                                ? "bg-[#6ba7a0] text-white"
                                : active
                                  ? "bg-[#1e5a6e] text-white ring-4 ring-[#1e5a6e]/15"
                                  : "bg-[#f1f5f8] text-[#94a3b8]"
                            }`}
                          >
                            {done ? (
                              <Check className="h-4 w-4" />
                            ) : active ? (
                              <Calendar className="h-4 w-4" />
                            ) : (
                              <Flag className="h-3.5 w-3.5" />
                            )}
                          </span>
                          <div
                            className={`h-0.5 w-full rounded-full ${
                              done
                                ? "bg-[#6ba7a0]"
                                : active
                                  ? "bg-[#1e5a6e]"
                                  : "bg-[#e2e8f0]"
                            }`}
                          />
                          <span
                            className={`text-[10px] leading-tight ${
                              active ? "font-semibold text-[#0d2b45]" : "text-[#5b6b7a]"
                            }`}
                          >
                            {label}
                          </span>
                        </li>
                      );
                    })}
                  </ol>
                </CardContent>
              </Card>

              {/* Interview & slot picker card */}
              {app.interview && (
                <Card className="rounded-2xl border-[#e2e8f0] bg-white shadow-xs">
                  <CardContent className="space-y-4 p-4 text-xs">
                    {app.interview.is_rescheduled && (
                      <div className="flex items-start gap-2 rounded-xl border border-[#f4d078] bg-[#fef7e0] p-3 text-[#78350f]">
                        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#d97706]" />
                        <span>
                          <strong>Ce message remplace et annule tout créneau précédent.</strong>
                        </span>
                      </div>
                    )}

                    <div className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="text-base font-semibold text-[#0d2b45]">
                          {slots.length > 0 ? "Choisissez votre créneau d'entretien" : "Votre entretien"}
                        </h3>
                        <StatusBadge status={app.interview.status} />
                      </div>
                      <p className="text-xs text-[#5b6b7a]">
                        {INTERVIEW_TYPE_LABELS[app.interview.interview_type]} ·{" "}
                        {app.interview.location_or_link ?? "Visioconférence"}
                      </p>
                    </div>

                    {slots.length > 0 && (
                      <div className="flex items-start gap-2 rounded-xl border border-[#f4d078] bg-[#fef7e0] p-3 text-[#78350f]">
                        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#d97706]" />
                        <span>
                          Les noms des évaluateurs restent confidentiels jusqu&apos;à la
                          confirmation finale.
                        </span>
                      </div>
                    )}

                    {app.interview.location_or_link && (
                      <p className="flex items-center gap-1.5 text-[#5b6b7a]">
                        <MapPin className="h-3.5 w-3.5 text-[#1e5a6e]" />
                        {app.interview.location_or_link}
                      </p>
                    )}

                    {app.interview.instructions && (
                      <p className="rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-3 text-[#0d2b45]">
                        <strong>Consignes :</strong> {app.interview.instructions}
                      </p>
                    )}

                    {app.interview.status === "RESCHEDULE_REQUESTED" && (
                      <p>Votre demande de report est transmise. De nouvelles dates suivront par e-mail.</p>
                    )}
                    {app.interview.status === "CANCELLED_EVALUATOR" && (
                      <p>
                        Ce rendez-vous est annulé, ne vous déplacez pas. De nouvelles dates suivront
                        par e-mail.
                      </p>
                    )}

                    {app.interview.confirmed_slot && (
                      <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-emerald-950">
                        <p className="font-semibold">Créneau déjà confirmé</p>
                        <p className="mt-0.5">
                          Votre entretien est fixé au{" "}
                          <strong>
                            {new Date(app.interview.confirmed_slot.start_at).toLocaleString(
                              "fr-FR",
                              {
                                weekday: "long",
                                day: "numeric",
                                month: "long",
                                hour: "2-digit",
                                minute: "2-digit",
                              },
                            )}
                          </strong>
                          . Un e-mail récapitulatif vous a été envoyé.
                        </p>
                      </div>
                    )}

                    {slots.length > 0 && (
                      <div className="space-y-2.5">
                        {slots.map((slot) => {
                          const selected = activeSlotId === slot.slot_id;
                          return (
                            <button
                              key={slot.slot_id}
                              type="button"
                              onClick={() => setSelectedSlotId(slot.slot_id)}
                              className={`flex w-full items-center justify-between rounded-xl border p-3.5 text-left transition-colors ${
                                selected
                                  ? "border-[#1e5a6e] bg-[#eef3f7]"
                                  : "border-[#e2e8f0] bg-white hover:bg-[#f7f9fb]"
                              }`}
                            >
                              <div className="flex items-center gap-3">
                                <span
                                  className={`flex h-4 w-4 items-center justify-center rounded-full border ${
                                    selected ? "border-[#1e5a6e]" : "border-[#94a3b8]"
                                  }`}
                                >
                                  {selected && (
                                    <span className="h-2 w-2 rounded-full bg-[#1e5a6e]" />
                                  )}
                                </span>
                                <div>
                                  <p className="font-semibold text-[#0d2b45] capitalize">
                                    {new Date(slot.start_at).toLocaleDateString("fr-FR", {
                                      weekday: "long",
                                      day: "numeric",
                                      month: "long",
                                      year: "numeric",
                                    })}
                                  </p>
                                  <p className="flex items-center gap-1 text-[11px] text-[#5b6b7a]">
                                    <Clock className="h-3 w-3" />
                                    {new Date(slot.start_at).toLocaleTimeString("fr-FR", {
                                      hour: "2-digit",
                                      minute: "2-digit",
                                    })}{" "}
                                    –{" "}
                                    {new Date(slot.end_at).toLocaleTimeString("fr-FR", {
                                      hour: "2-digit",
                                      minute: "2-digit",
                                    })}
                                  </p>
                                </div>
                              </div>
                              <span className="text-[11px] font-medium text-[#1e5a6e]">
                                Disponible
                              </span>
                            </button>
                          );
                        })}

                        <Button
                          type="button"
                          disabled={!activeSlotId || selectSlotMutation.isPending}
                          onClick={() =>
                            activeSlotId &&
                            selectSlotMutation.mutate({
                              interviewId: app.interview!.id,
                              slotId: activeSlotId,
                            })
                          }
                          className="h-10 w-full rounded-xl bg-[#1e5a6e] text-xs font-medium text-white hover:bg-[#164656]"
                        >
                          <CheckCircle2 className="mr-1.5 h-4 w-4" />
                          Confirmer ce créneau
                        </Button>

                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => setRescheduleOpen((o) => !o)}
                          className="h-10 w-full rounded-xl border-[#e2e8f0] bg-white text-xs text-[#0d2b45]"
                        >
                          Aucune de ces dates ne me convient
                        </Button>

                        {rescheduleOpen && (
                          <div className="space-y-2 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-3">
                            <Textarea
                              rows={2}
                              value={constraintText}
                              onChange={(e) => setConstraintText(e.target.value)}
                              placeholder="Ex. Examen mardi matin, disponible jeudi toute la journée..."
                              className="bg-white text-xs"
                            />
                            <Button
                              type="button"
                              size="sm"
                              disabled={!constraintText.trim() || rescheduleMutation.isPending}
                              onClick={() => rescheduleMutation.mutate(app.interview!.id)}
                              className="rounded-lg bg-[#1e5a6e] text-white"
                            >
                              Envoyer ma contrainte
                            </Button>
                          </div>
                        )}
                      </div>
                    )}
                  </CardContent>
                </Card>
              )}
            </div>
          );
        })}

        <p className="pt-2 text-center text-[11px] text-[#5b6b7a]">
          Doxa Recrutement · Espace candidat sécurisé
        </p>
      </main>
    </div>
  );
}
