import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Check, CheckCircle2, Info, MapPin } from "lucide-react";
import { useParams } from "react-router-dom";
import {
  getCandidateMagicSpace,
  requestCandidateReschedule,
  selectCandidateSlot,
} from "@/api/candidate";
import { ApiError } from "@/api/client";
import type { ApplicationStatus } from "@/api/enums";
import { ErrorState, Expired410View, LoadingState } from "@/components/StateViews";
import { INTERVIEW_TYPE_LABELS, StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";

const CANDIDATE_STEPS = ["Reçue", "En cours d'examen", "Entretien", "Décision"];

function stepIndexForStatus(status: ApplicationStatus): number {
  if (status === "RECEIVED") return 1;
  if (status === "PRESELECTED" || status === "REJECTED") return 2;
  if (status === "INTERVIEW_SCHEDULED" || status === "EVALUATED" || status === "COMPLEMENT_REQUESTED") {
    return 3;
  }
  return 4;
}

export function CandidatePage() {
  const { token = "demo-token" } = useParams();
  const queryClient = useQueryClient();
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
    mutationFn: (slotId: string) => selectCandidateSlot(token, slotId),
    onSuccess: () => {
      setSlotError(null);
      queryClient.invalidateQueries({ queryKey: ["candidate-magic", token] });
      setBanner("Créneau confirmé ! Un e-mail récapitulatif vient de vous être envoyé.");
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
    mutationFn: () => requestCandidateReschedule(token, constraintText.trim()),
    onSuccess: () => {
      setRescheduleOpen(false);
      setConstraintText("");
      queryClient.invalidateQueries({ queryKey: ["candidate-magic", token] });
      setBanner("Votre contrainte a été transmise à l'équipe de recrutement.");
    },
  });

  if (spaceQuery.isLoading) {
    return (
      <div className="min-h-screen bg-slate-50 p-4">
        <div className="mx-auto max-w-xl pt-10">
          <LoadingState label="Chargement de votre espace candidat..." />
        </div>
      </div>
    );
  }

  if (spaceQuery.error instanceof ApiError && spaceQuery.error.status === 410) {
    return <Expired410View />;
  }

  if (spaceQuery.isError || !spaceQuery.data) {
    return (
      <div className="min-h-screen bg-slate-50 p-4">
        <div className="mx-auto max-w-xl pt-10">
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
    <div className="min-h-screen bg-slate-50 pb-12">
      {/* Minimal mobile-first header (no sidebar, no AI) */}
      <header className="border-b bg-white px-4 py-3">
        <div className="mx-auto flex max-w-xl items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">
              D
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-900">Doxa Recrutement</p>
              <p className="text-[11px] text-slate-500">Suivi personnel — sans compte</p>
            </div>
          </div>
          <Badge variant="outline" className="text-xs">
            {data.candidate_name}
          </Badge>
        </div>
      </header>

      <main className="mx-auto max-w-xl space-y-5 px-4 pt-6">
        {banner && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{banner}</span>
          </div>
        )}

        {slotError && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900">
            {slotError}
          </div>
        )}

        {data.applications.map((app) => {
          const currentStep = stepIndexForStatus(app.status);
          return (
            <Card key={app.application_id} className="shadow-xs">
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <CardTitle className="text-base">{app.offer_title}</CardTitle>
                    <CardDescription className="text-xs">
                      Candidature rattachée à {data.candidate_email}
                    </CardDescription>
                  </div>
                  <StatusBadge status={app.status} />
                </div>
              </CardHeader>

              <CardContent className="space-y-5">
                {/* 4-step candidate timeline */}
                <ol className="grid grid-cols-4 gap-1.5 text-center">
                  {CANDIDATE_STEPS.map((label, idx) => {
                    const step = idx + 1;
                    const done = step < currentStep;
                    const active = step === currentStep;
                    return (
                      <li key={label} className="flex flex-col items-center gap-1">
                        <span
                          className={`flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-semibold ${
                            done
                              ? "bg-emerald-600 text-white"
                              : active
                                ? "bg-blue-600 text-white"
                                : "bg-slate-200 text-slate-500"
                          }`}
                        >
                          {done ? <Check className="h-3.5 w-3.5" /> : step}
                        </span>
                        <span className="text-[10px] leading-tight text-slate-600">{label}</span>
                      </li>
                    );
                  })}
                </ol>

                {app.interview && (
                  <div className="space-y-3 rounded-xl border bg-slate-50/80 p-4 text-xs">
                    {app.interview.is_rescheduled && (
                      <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-amber-950">
                        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                        <span>
                          <strong>Ce message remplace et annule tout créneau précédent.</strong>
                        </span>
                      </div>
                    )}

                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">
                        {INTERVIEW_TYPE_LABELS[app.interview.interview_type]}
                      </span>
                      <StatusBadge status={app.interview.status} />
                    </div>

                    {app.interview.location_or_link && (
                      <p className="flex items-center gap-1.5 text-slate-700">
                        <MapPin className="h-3.5 w-3.5 text-slate-500" />
                        {app.interview.location_or_link}
                      </p>
                    )}

                    {app.interview.instructions && (
                      <p className="rounded-md bg-white p-2.5 text-slate-700">
                        <strong>Consignes :</strong> {app.interview.instructions}
                      </p>
                    )}

                    {app.interview.confirmed_slot && (
                      <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-emerald-950">
                        <p className="font-semibold">Créneau officiel confirmé :</p>
                        <p className="mt-0.5">
                          {new Date(app.interview.confirmed_slot.start_at).toLocaleString("fr-FR", {
                            weekday: "long",
                            day: "numeric",
                            month: "long",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </p>
                      </div>
                    )}

                    {app.interview.proposed_slots.length > 0 && (
                      <div className="space-y-2 pt-1">
                        <p className="font-semibold text-slate-800">
                          Choisissez un créneau compatible :
                        </p>
                        <div className="space-y-2">
                          {app.interview.proposed_slots.map((slot) => (
                            <Button
                              key={slot.slot_id}
                              type="button"
                              variant="outline"
                              className="w-full justify-between bg-white text-xs"
                              disabled={selectSlotMutation.isPending}
                              onClick={() => selectSlotMutation.mutate(slot.slot_id)}
                            >
                              <span className="flex items-center gap-2">
                                <Calendar className="h-3.5 w-3.5 text-blue-600" />
                                {new Date(slot.start_at).toLocaleString("fr-FR", {
                                  weekday: "short",
                                  day: "numeric",
                                  month: "short",
                                  hour: "2-digit",
                                  minute: "2-digit",
                                })}
                              </span>
                              <span className="font-semibold text-blue-700">Confirmer</span>
                            </Button>
                          ))}
                        </div>

                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          className="w-full text-xs text-slate-600"
                          onClick={() => setRescheduleOpen((o) => !o)}
                        >
                          Aucune de ces dates ne me convient
                        </Button>

                        {rescheduleOpen && (
                          <div className="space-y-2 rounded-lg border bg-white p-3">
                            <Textarea
                              rows={2}
                              value={constraintText}
                              onChange={(e) => setConstraintText(e.target.value)}
                              placeholder="Ex. Examen mardi matin, disponible jeudi toute la journée..."
                            />
                            <Button
                              type="button"
                              size="sm"
                              disabled={!constraintText.trim() || rescheduleMutation.isPending}
                              onClick={() => rescheduleMutation.mutate()}
                            >
                              Envoyer ma contrainte
                            </Button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          );
        })}
      </main>
    </div>
  );
}
