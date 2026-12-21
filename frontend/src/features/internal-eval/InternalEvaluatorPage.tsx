import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Calendar, CheckCircle2, Plus, RotateCcw } from "lucide-react";
import type { InterviewType } from "@/api/enums";
import { createInterview, listInterviews, rescheduleInterview } from "@/api/interviews";
import type { Interview } from "@/api/types";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { INTERVIEW_TYPE_LABELS, StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const EVALUATORS = [
  { id: "mock-operational_evaluator", name: "Mehdi (Éval. Opérationnel)", skills: ["Power BI", "SQL", "Architecture"] },
  { id: "eval-2", name: "Karim (Éval. Opérationnel)", skills: ["SQL", "Bases de données", "Python"] },
];

export function InternalEvaluatorPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"calendar" | "schedule" | "complements">("calendar");
  const [rescheduleTarget, setRescheduleTarget] = useState<Interview | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Schedule form state
  const [interviewType, setInterviewType] = useState<InterviewType>("TECHNICAL");
  const [skillFilter, setSkillFilter] = useState("");
  const [selectedEvaluatorId, setSelectedEvaluatorId] = useState(EVALUATORS[0].id);
  const [dateTime, setDateTime] = useState("2026-12-24T10:00");
  const [locationOrLink, setLocationOrLink] = useState("Salle B2 / Visio");
  const [instructions, setInstructions] = useState("Préparer un cas pratique de 15 minutes.");

  const interviewsQuery = useQuery({
    queryKey: ["coordinator-interviews"],
    queryFn: () => listInterviews(),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      createInterview({
        application_id: "app-1",
        interview_type: interviewType,
        start_at: new Date(dateTime).toISOString(),
        end_at: new Date(new Date(dateTime).getTime() + 3600_000).toISOString(),
        location_or_link: locationOrLink,
        candidate_instructions: instructions,
        evaluator_ids: [selectedEvaluatorId],
        assigned_skills: skillFilter ? [skillFilter] : ["Power BI"],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["coordinator-interviews"] });
      setTab("calendar");
      setBanner("Entretien planifié — notification & créneaux envoyés au candidat.");
    },
  });

  const rescheduleMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      rescheduleInterview(id, {
        start_at: "2026-12-24T10:00:00Z",
        end_at: "2026-12-24T11:00:00Z",
        reason,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["coordinator-interviews"] });
      setRescheduleTarget(null);
      setBanner("Entretien reprogrammé — ancien créneau annulé et candidat notifié.");
    },
  });

  const interviews = interviewsQuery.data ?? [];
  const urgentAlerts = interviews.filter(
    (i) => i.status === "CANCELLED_EVALUATOR" || i.status === "RESCHEDULE_REQUESTED",
  );
  const filteredEvaluators = EVALUATORS.filter((ev) =>
    !skillFilter.trim()
      ? true
      : ev.skills.some((s) => s.toLowerCase().includes(skillFilter.toLowerCase())),
  );

  return (
    <AppShell title="Espace Évaluateur interne">
      <div className="space-y-6">
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            size="sm"
            variant={tab === "calendar" ? "default" : "outline"}
            onClick={() => setTab("calendar")}
          >
            <Calendar className="mr-1.5 h-4 w-4" />
            Calendrier global ({interviews.length})
          </Button>
          <Button
            type="button"
            size="sm"
            variant={tab === "schedule" ? "default" : "outline"}
            onClick={() => setTab("schedule")}
          >
            <Plus className="mr-1.5 h-4 w-4" />
            Planifier & Assigner
          </Button>
          <Button
            type="button"
            size="sm"
            variant={tab === "complements" ? "default" : "outline"}
            onClick={() => setTab("complements")}
          >
            Compléments demandés (1)
          </Button>
        </div>

        {banner && (
          <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4" />
              {banner}
            </span>
            <button type="button" onClick={() => setBanner(null)} className="text-xs underline">
              Fermer
            </button>
          </div>
        )}

        {tab === "calendar" && (
          <div className="space-y-4">
            {urgentAlerts.length > 0 && (
              <div className="rounded-xl border border-red-200 bg-red-50/70 p-4">
                <p className="flex items-center gap-2 text-sm font-semibold text-red-900">
                  <AlertTriangle className="h-4 w-4" />
                  Alertes à traiter ({urgentAlerts.length})
                </p>
                <p className="mt-1 text-xs text-red-800">
                  Des entretiens ont été annulés par un évaluateur ou ont reçu une demande de report candidat.
                </p>
              </div>
            )}

            <div className="grid gap-4 md:grid-cols-2">
              {interviews.map((iv) => (
                <Card key={iv.id}>
                  <CardHeader>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <CardTitle className="text-base">{iv.candidate_name ?? "Candidat"}</CardTitle>
                        <CardDescription>{INTERVIEW_TYPE_LABELS[iv.interview_type]}</CardDescription>
                      </div>
                      <StatusBadge status={iv.status} />
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2.5 text-xs">
                    <p>
                      <strong>Créneau :</strong>{" "}
                      {iv.start_at ? new Date(iv.start_at).toLocaleString("fr-FR") : "À définir"}
                    </p>
                    <p>
                      <strong>Lieu / Lien :</strong> {iv.location_or_link ?? "—"}
                    </p>
                    {iv.candidate_constraint_text && (
                      <p className="rounded-md border border-amber-200 bg-amber-50 p-2 text-amber-900">
                        <strong>Contrainte candidat :</strong> {iv.candidate_constraint_text}
                      </p>
                    )}
                    <div className="flex flex-wrap gap-1">
                      {iv.evaluators.flatMap((e) => e.assigned_skills).map((sk) => (
                        <Badge key={sk} variant="secondary" className="text-[11px]">
                          {sk}
                        </Badge>
                      ))}
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setRescheduleTarget(iv)}
                    >
                      <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                      Reprogrammer
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {tab === "schedule" && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Planifier un entretien & assigner par compétence</CardTitle>
              <CardDescription>
                Sélectionnez les évaluateurs opérationnels compétents et précisez les consignes candidat.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Filtrer évaluateurs par compétence</Label>
                  <Input
                    value={skillFilter}
                    onChange={(e) => setSkillFilter(e.target.value)}
                    placeholder="Ex. Power BI, SQL..."
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Évaluateur assigné</Label>
                  <select
                    value={selectedEvaluatorId}
                    onChange={(e) => setSelectedEvaluatorId(e.target.value)}
                    className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  >
                    {filteredEvaluators.map((ev) => (
                      <option key={ev.id} value={ev.id}>
                        {ev.name} ({ev.skills.join(", ")})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label>Type d&apos;évaluation</Label>
                  <select
                    value={interviewType}
                    onChange={(e) => setInterviewType(e.target.value as InterviewType)}
                    className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  >
                    <option value="HR">Entretien RH</option>
                    <option value="TECHNICAL">Entretien technique</option>
                    <option value="PRACTICAL_TEST">Test pratique</option>
                    <option value="MANAGER">Entretien Manager</option>
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label>Date & heure</Label>
                  <Input
                    type="datetime-local"
                    value={dateTime}
                    onChange={(e) => setDateTime(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Lieu / Lien visio</Label>
                  <Input value={locationOrLink} onChange={(e) => setLocationOrLink(e.target.value)} />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label>Consignes pour le candidat</Label>
                <Textarea
                  rows={2}
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                />
              </div>

              <Button
                type="button"
                onClick={() => createMutation.mutate()}
                disabled={createMutation.isPending}
              >
                Créer l&apos;entretien et notifier
              </Button>
            </CardContent>
          </Card>
        )}

        {tab === "complements" && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Compléments demandés depuis l&apos;étape 9</CardTitle>
              <CardDescription>
                Dossiers renvoyés par la DRH ou le Manager pour une évaluation complémentaire.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-sm font-medium">Karim Mansouri — Analyste Données Bancaires</p>
                <p className="text-xs text-slate-500">
                  Motif DRH : Vérifier l&apos;expérience réelle en secteur bancaire.
                </p>
              </div>
              <Button type="button" size="sm" onClick={() => setTab("schedule")}>
                Planifier complément
              </Button>
            </CardContent>
          </Card>
        )}
      </div>

      <ConfirmModal
        open={Boolean(rescheduleTarget)}
        onOpenChange={(open) => !open && setRescheduleTarget(null)}
        title={`Reprogrammer — ${rescheduleTarget?.candidate_name ?? ""}`}
        description="L'ancien créneau sera explicitement annulé et le candidat recevra le nouveau créneau par email."
        confirmLabel="Confirmer la reprogrammation"
        requireReason
        reasonPlaceholder="Ex. Indisponibilité de Mehdi — réassigné jeudi 10h..."
        onConfirm={(reason) => {
          if (!rescheduleTarget) return;
          rescheduleMutation.mutate({ id: rescheduleTarget.id, reason });
        }}
      />
    </AppShell>
  );
}
