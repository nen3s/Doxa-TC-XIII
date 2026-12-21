import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, CheckCircle2, List, Plus, RotateCcw, Sparkles } from "lucide-react";
import type { InterviewStatus, InterviewType } from "@/api/enums";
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
  {
    id: "mock-operational_evaluator",
    name: "Mehdi Rahmani (Principal)",
    skills: ["Architecture", "Power BI", "SQL"],
    availability: "Indisponible 22–23 déc.",
    available: false,
  },
  {
    id: "eval-2",
    name: "Nassim Benali (Principal)",
    skills: ["BDD & SQL avancé", "SQL", "Python"],
    availability: "Disponible",
    available: true,
  },
  {
    id: "eval-3",
    name: "Yacine Toumi (Évaluateur interne)",
    skills: ["Communication & posture RH"],
    availability: "Disponible",
    available: true,
  },
];

const MATRIX_SKILLS = [
  { id: "sk-1", label: "Architecture & modélisation analytique", qualified: 2 },
  { id: "sk-2", label: "BDD & SQL avancé", qualified: 2 },
  { id: "sk-3", label: "Diagnostic d'incidents & gouvernance", qualified: 1 },
  { id: "sk-4", label: "Communication & posture RH", qualified: 1 },
];

const COMPLEMENTS = [
  {
    id: "comp-1",
    candidate: "Sarah Haddad · Analyste de données",
    requestedBy: "Samira Khelifi (DRH) · 20 déc. 2026",
    reason:
      "Organiser un entretien complémentaire axé sur la gouvernance des données multi-sites suite à la divergence Manager.",
  },
  {
    id: "comp-2",
    candidate: "Karim Boudiaf · Chargé de clientèle — Oran",
    requestedBy: "Nassim Benali (Manager) · 19 déc. 2026",
    reason:
      "Vérifier la maîtrise de l'outil CRM et la gestion des réclamations grands comptes en mise en situation.",
  },
];

export function InternalEvaluatorPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"calendar" | "matrix" | "complements" | "schedule">("calendar");
  const [viewMode, setViewMode] = useState<"list" | "week">("list");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [rescheduleTarget, setRescheduleTarget] = useState<Interview | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState("Sarah Haddad — Analyste de données");
  const [assignments, setAssignments] = useState<Record<string, string>>({
    "sk-1": "mock-operational_evaluator",
    "sk-2": "eval-2",
    "sk-3": "mock-operational_evaluator",
    "sk-4": "eval-3",
  });
  const [banner, setBanner] = useState<string | null>(null);

  // Manual schedule form
  const [interviewType, setInterviewType] = useState<InterviewType>("TECHNICAL");
  const [selectedEvaluatorId, setSelectedEvaluatorId] = useState(EVALUATORS[1].id);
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
        assigned_skills: ["Power BI", "SQL"],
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

  const interviews = (interviewsQuery.data ?? []).filter((iv) =>
    statusFilter === "ALL" ? true : iv.status === (statusFilter as InterviewStatus),
  );

  return (
    <AppShell
      title="Espace Évaluateur interne"
      breadcrumbSection="Espace Évaluateur interne"
      activeNavKey={tab === "schedule" ? "calendar" : tab}
      onNavSelect={(key) => setTab(key as typeof tab)}
    >
      <div className="space-y-6">
        {banner && (
          <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4" />
              {banner}
            </span>
            <button type="button" onClick={() => setBanner(null)} className="text-xs underline">
              Fermer
            </button>
          </div>
        )}

        {/* VIEW 1: CALENDRIER GLOBAL DES ENTRETIENS (Figma 137:601) */}
        {tab === "calendar" && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                  Calendrier global des entretiens
                </h1>
                <p className="text-sm text-[#5b6b7a]">
                  Vue semaine ou liste · Filtrer par offre, évaluateur ou statut.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex rounded-xl border border-[#e2e8f0] bg-white p-0.5">
                  <button
                    type="button"
                    onClick={() => setViewMode("list")}
                    className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-medium ${
                      viewMode === "list" ? "bg-[#1e5a6e] text-white" : "text-[#5b6b7a]"
                    }`}
                  >
                    <List className="h-3.5 w-3.5" />
                    Liste
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewMode("week")}
                    className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-medium ${
                      viewMode === "week" ? "bg-[#1e5a6e] text-white" : "text-[#5b6b7a]"
                    }`}
                  >
                    <Calendar className="h-3.5 w-3.5" />
                    Semaine
                  </button>
                </div>
                <Button
                  type="button"
                  onClick={() => setTab("schedule")}
                  className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                >
                  <Plus className="mr-1.5 h-4 w-4" />
                  Planifier / Reprogrammer
                </Button>
              </div>
            </div>

            {/* AI quick-action box */}
            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardContent className="space-y-3 p-4">
                <div className="inline-flex items-center gap-1.5 rounded-full bg-[#eef3f7] px-3 py-1 text-xs font-medium text-[#0d2b45]">
                  <Sparkles className="h-3.5 w-3.5 text-[#1e5a6e]" />
                  Assistance IA (F16, F17) — validation humaine requise
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => setTab("schedule")}
                    className="rounded-xl border-[#e2e8f0] text-xs text-[#0d2b45]"
                  >
                    Organiser les entretiens des présélectionnés
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      const cancelled = interviews.find((i) => i.status === "CANCELLED_EVALUATOR");
                      if (cancelled) setRescheduleTarget(cancelled);
                    }}
                    className="rounded-xl border-[#e2e8f0] text-xs text-[#0d2b45]"
                  >
                    Reprogrammer les entretiens de Mehdi
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* Filters + Table */}
            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardContent className="space-y-4 p-4">
                <div className="grid gap-3 sm:grid-cols-3">
                  <select className="h-9 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-xs text-[#0d2b45]">
                    <option>Toutes les offres</option>
                    <option>Analyste de données</option>
                    <option>Chargé de clientèle</option>
                  </select>
                  <select className="h-9 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-xs text-[#0d2b45]">
                    <option>Tous les évaluateurs</option>
                    {EVALUATORS.map((e) => (
                      <option key={e.id}>{e.name}</option>
                    ))}
                  </select>
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="h-9 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-xs text-[#0d2b45]"
                  >
                    <option value="ALL">Tous les statuts</option>
                    <option value="CANCELLED_EVALUATOR">Annulé évaluateur</option>
                    <option value="RESCHEDULE_REQUESTED">Reprogrammation demandée</option>
                    <option value="CONFIRMED">Confirmé</option>
                    <option value="PROPOSED">Créneaux envoyés</option>
                  </select>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#e2e8f0] text-[11px] font-semibold tracking-wider text-[#5b6b7a] uppercase">
                      <tr>
                        <th className="py-2.5 pr-4">Date & type</th>
                        <th className="py-2.5 pr-4">Candidat & offre</th>
                        <th className="py-2.5 pr-4">Évaluateur</th>
                        <th className="py-2.5 pr-4">Statut</th>
                        <th className="py-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f1f5f8]">
                      {interviews.map((iv) => (
                        <tr
                          key={iv.id}
                          className={
                            iv.status === "RESCHEDULE_REQUESTED" ? "bg-[#fefaf0]" : undefined
                          }
                        >
                          <td className="py-3.5 pr-4 text-xs">
                            <p className="font-medium text-[#0d2b45]">
                              {iv.start_at
                                ? new Date(iv.start_at).toLocaleString("fr-FR", {
                                    weekday: "short",
                                    day: "numeric",
                                    month: "short",
                                    hour: "2-digit",
                                    minute: "2-digit",
                                  })
                                : "À définir"}
                            </p>
                            <p className="text-[#5b6b7a]">
                              {INTERVIEW_TYPE_LABELS[iv.interview_type]}
                            </p>
                          </td>
                          <td className="py-3.5 pr-4 text-xs">
                            <p className="font-medium text-[#0d2b45]">
                              {iv.candidate_name ?? "Candidat"}
                            </p>
                            <p className="text-[#5b6b7a]">Analyste Données Bancaires</p>
                          </td>
                          <td className="py-3.5 pr-4 text-xs text-[#0d2b45]">
                            {iv.status === "CANCELLED_EVALUATOR"
                              ? "Mehdi Rahmani (indisponible)"
                              : "Équipe assignée"}
                          </td>
                          <td className="py-3.5 pr-4">
                            <StatusBadge status={iv.status} />
                          </td>
                          <td className="py-3.5 text-right">
                            <Button
                              type="button"
                              size="sm"
                              variant={
                                iv.status === "CANCELLED_EVALUATOR" ? "default" : "outline"
                              }
                              onClick={() => setRescheduleTarget(iv)}
                              className={
                                iv.status === "CANCELLED_EVALUATOR"
                                  ? "rounded-lg bg-[#1e5a6e] text-white hover:bg-[#164656]"
                                  : "rounded-lg border-[#e2e8f0]"
                              }
                            >
                              <RotateCcw className="mr-1 h-3 w-3" />
                              {iv.status === "RESCHEDULE_REQUESTED"
                                ? "Proposer créneaux"
                                : "Reprogrammer"}
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {/* VIEW 2: MATRICE COMPÉTENCES ↔ ÉVALUATEURS (Figma 137:426) */}
        {tab === "matrix" && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                  Matrice compétences ↔ évaluateurs
                </h1>
                <p className="text-sm text-[#5b6b7a]">
                  Sélectionnez les évaluateurs opérationnels compétents pour chaque candidat
                  présélectionné (grille <Badge variant="secondary">v1.0</Badge>).
                </p>
              </div>
              <Button
                type="button"
                onClick={() => setBanner("Affectations enregistrées pour ce candidat.")}
                className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
              >
                Enregistrer les affectations
              </Button>
            </div>

            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#0d2b45] text-xs font-semibold text-white">
                    SH
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold tracking-wider text-[#1e5a6e] uppercase">
                      CANDIDAT PRÉSÉLECTIONNÉ ACTIF
                    </p>
                    <p className="text-sm font-semibold text-[#0d2b45]">{selectedCandidate}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-[#5b6b7a]">Changer de candidat :</span>
                  <select
                    value={selectedCandidate}
                    onChange={(e) => setSelectedCandidate(e.target.value)}
                    className="h-9 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-xs text-[#0d2b45]"
                  >
                    <option>Sarah Haddad — Analyste de données</option>
                    <option>Amina Khelifi — Analyste de données</option>
                  </select>
                </div>
              </CardContent>
            </Card>

            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardContent className="p-4">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#e2e8f0] text-[11px] font-semibold tracking-wider text-[#5b6b7a] uppercase">
                      <tr>
                        <th className="py-2.5 pr-4">Compétence requise (grille v1.0)</th>
                        <th className="py-2.5 pr-4">Évaluateur opérationnel sélectionné</th>
                        <th className="py-2.5 pr-4">Disponibilité</th>
                        <th className="py-2.5 text-right">Habilités</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f1f5f8]">
                      {MATRIX_SKILLS.map((sk) => {
                        const assignedId = assignments[sk.id];
                        const ev = EVALUATORS.find((e) => e.id === assignedId) ?? EVALUATORS[0];
                        return (
                          <tr key={sk.id}>
                            <td className="py-3.5 pr-4 text-xs font-medium text-[#0d2b45]">
                              {sk.label}
                            </td>
                            <td className="py-3.5 pr-4">
                              <select
                                value={assignedId}
                                onChange={(e) =>
                                  setAssignments((prev) => ({ ...prev, [sk.id]: e.target.value }))
                                }
                                className="h-9 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-xs text-[#0d2b45]"
                              >
                                {EVALUATORS.map((opt) => (
                                  <option key={opt.id} value={opt.id}>
                                    {opt.name}
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td className="py-3.5 pr-4">
                              <Badge
                                variant="outline"
                                className={
                                  ev.available
                                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                                    : "border-amber-300 bg-amber-50 text-amber-900"
                                }
                              >
                                {ev.availability}
                              </Badge>
                            </td>
                            <td className="py-3.5 text-right text-xs font-medium text-[#0d2b45]">
                              {sk.qualified}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        )}

        {/* VIEW 3: BOÎTE « COMPLÉMENTS DEMANDÉS » (Figma 137:303) */}
        {tab === "complements" && (
          <div className="space-y-5">
            <div className="space-y-1">
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                Boîte « Compléments demandés »
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Demandes d&apos;évaluation complémentaire renvoyées par la DRH ou le Manager depuis
                l&apos;étape 9 (Centre de décision).
              </p>
            </div>

            <div className="space-y-4">
              {COMPLEMENTS.map((comp) => (
                <Card key={comp.id} className="rounded-2xl border-[#e2e8f0] bg-white">
                  <CardContent className="space-y-3 p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge className="bg-amber-100 text-amber-900 hover:bg-amber-100">
                          Complément demandé
                        </Badge>
                        <Badge variant="outline" className="border-[#e2e8f0] text-[#5b6b7a]">
                          Étape 9 · Centre de décision
                        </Badge>
                      </div>
                      <span className="text-xs text-[#5b6b7a]">Demandé par {comp.requestedBy}</span>
                    </div>

                    <p className="text-base font-semibold text-[#0d2b45]">{comp.candidate}</p>
                    <p className="rounded-xl bg-[#f7f9fb] p-3 text-xs text-[#5b6b7a]">
                      Motif : « {comp.reason} »
                    </p>

                    <Button
                      type="button"
                      size="sm"
                      onClick={() => setTab("schedule")}
                      className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                    >
                      Planifier l&apos;entretien complémentaire
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* MANUAL SCHEDULE SUB-VIEW */}
        {tab === "schedule" && (
          <Card className="rounded-2xl border-[#e2e8f0] bg-white">
            <CardHeader>
              <CardTitle className="text-base text-[#0d2b45]">
                Planifier un entretien & assigner
              </CardTitle>
              <CardDescription>
                Sélectionnez le type d&apos;évaluation, le créneau et les consignes candidat.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Évaluateur assigné</Label>
                  <select
                    value={selectedEvaluatorId}
                    onChange={(e) => setSelectedEvaluatorId(e.target.value)}
                    className="flex h-10 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-sm"
                  >
                    {EVALUATORS.map((ev) => (
                      <option key={ev.id} value={ev.id}>
                        {ev.name} ({ev.availability})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label>Type d&apos;évaluation</Label>
                  <select
                    value={interviewType}
                    onChange={(e) => setInterviewType(e.target.value as InterviewType)}
                    className="flex h-10 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-sm"
                  >
                    <option value="HR">Entretien RH</option>
                    <option value="TECHNICAL">Entretien technique</option>
                    <option value="PRACTICAL_TEST">Test pratique</option>
                    <option value="MANAGER">Entretien Manager</option>
                  </select>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Date & heure</Label>
                  <Input
                    type="datetime-local"
                    value={dateTime}
                    onChange={(e) => setDateTime(e.target.value)}
                    className="rounded-xl bg-[#f7f9fb]"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Lieu / Lien visio</Label>
                  <Input
                    value={locationOrLink}
                    onChange={(e) => setLocationOrLink(e.target.value)}
                    className="rounded-xl bg-[#f7f9fb]"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label>Consignes pour le candidat</Label>
                <Textarea
                  rows={2}
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                  className="rounded-xl bg-[#f7f9fb]"
                />
              </div>

              <div className="flex gap-2">
                <Button
                  type="button"
                  onClick={() => createMutation.mutate()}
                  disabled={createMutation.isPending}
                  className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                >
                  Créer l&apos;entretien et notifier
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setTab("calendar")}
                  className="rounded-xl border-[#e2e8f0]"
                >
                  Retour au calendrier
                </Button>
              </div>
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
