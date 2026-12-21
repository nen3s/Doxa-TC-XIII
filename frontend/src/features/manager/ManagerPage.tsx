import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFieldArray, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, Plus, Sparkles, Trash2 } from "lucide-react";
import { z } from "zod";
import type { CriterionCategory, FinalVote, ManagerStance, RequestReason, RequestStatus } from "@/api/enums";
import { createRequest, listRequests, updateRequest } from "@/api/requests";
import type { RecruitmentRequest } from "@/api/types";
import { AppShell } from "@/components/AppShell";
import { DataTable, type Column } from "@/components/DataTable";
import { ScoreCard } from "@/components/ScoreCard";
import { StatusBadge } from "@/components/StatusBadge";
import { Stepper9 } from "@/components/Stepper9";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const criterionSchema = z.object({
  label: z.string().min(2, "Libellé requis"),
  category: z.enum(["TECH", "REASONING", "SOFT", "MUST_HAVE"]),
  weight: z.number().min(1).max(100),
  max_score: z.number().min(1).max(100),
});

const requestSchema = z
  .object({
    title: z.string().min(3, "Intitulé requis"),
    department: z.string().min(2, "Département requis"),
    reason: z.enum(["DEPARTURE", "CREATION", "WORKLOAD"]),
    reasonContext: z.string().optional(),
    locationsText: z.string().min(2, "Au moins un lieu requis"),
    headcount: z.number().min(1, "Minimum 1 poste"),
    target_date: z.string().optional(),
    missions: z.string().min(10, "Décrivez les missions"),
    mustHaveText: z.string().min(2, "Indiquez au moins une compétence indispensable"),
    learnableText: z.string().optional(),
    proposed_criteria: z.array(criterionSchema).min(1, "Au moins un critère requis"),
  })
  .refine((data) => data.proposed_criteria.reduce((s, c) => s + Number(c.weight), 0) === 100, {
    message: "La somme des pondérations de la grille doit être égale à 100 %.",
    path: ["proposed_criteria"],
  });

type RequestFormValues = z.infer<typeof requestSchema>;

const REQUEST_STEP: Record<RequestStatus, number> = {
  DRAFT: 1,
  SUBMITTED: 2,
  NEEDS_CLARIFICATION: 1,
  APPROVED: 3,
  REFUSED: 2,
};

const REASON_LABELS: Record<RequestReason, string> = {
  DEPARTURE: "Départ / Remplacement",
  CREATION: "Création de poste",
  WORKLOAD: "Hausse d'activité",
};

interface MockFinalist {
  id: string;
  candidateName: string;
  offerTitle: string;
  officialScore: number;
  hasDivergence: boolean;
  drhVote: FinalVote;
  managerVote: FinalVote;
}

const INITIAL_FINALISTS: MockFinalist[] = [
  {
    id: "app-final-1",
    candidateName: "Amine Benali",
    offerTitle: "Analyste Données Bancaires",
    officialScore: 16.8,
    hasDivergence: false,
    drhVote: "APPROVE",
    managerVote: "PENDING",
  },
];

export function ManagerPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"dashboard" | "form" | "validation">("dashboard");
  const [editingRequest, setEditingRequest] = useState<RecruitmentRequest | null>(null);
  const [aiPreview, setAiPreview] = useState<{
    missions: string;
    mustHave: string;
    learnable: string;
  } | null>(null);
  const [finalists, setFinalists] = useState<MockFinalist[]>(INITIAL_FINALISTS);
  const [opinionSent, setOpinionSent] = useState<Record<string, ManagerStance>>({});
  const [feedbackBanner, setFeedbackBanner] = useState<string | null>(null);

  const requestsQuery = useQuery({
    queryKey: ["manager-requests"],
    queryFn: () => listRequests(),
  });

  const form = useForm<RequestFormValues>({
    resolver: zodResolver(requestSchema),
    defaultValues: {
      title: "",
      department: "Direction Technique",
      reason: "CREATION",
      reasonContext: "",
      locationsText: "Alger",
      headcount: 1,
      target_date: "",
      missions: "",
      mustHaveText: "",
      learnableText: "",
      proposed_criteria: [
        { label: "Compétences techniques cœur", category: "TECH", weight: 50, max_score: 20 },
        { label: "Raisonnement & résolution", category: "REASONING", weight: 30, max_score: 20 },
        { label: "Communication & autonomie", category: "SOFT", weight: 20, max_score: 20 },
      ],
    },
  });

  const { fields, append, remove } = useFieldArray({
    control: form.control,
    name: "proposed_criteria",
  });

  const watchedCriteria = form.watch("proposed_criteria");
  const totalWeight = watchedCriteria.reduce((acc, c) => acc + (Number(c.weight) || 0), 0);
  const watchedReason = form.watch("reason");

  const saveMutation = useMutation({
    mutationFn: async ({ values, submit }: { values: RequestFormValues; submit: boolean }) => {
      const payload = {
        department: values.department,
        title: values.title,
        reason: values.reason,
        locations: values.locationsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        headcount: values.headcount,
        target_date: values.target_date || null,
        missions: values.missions,
        must_have_skills: values.mustHaveText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        learnable_skills: (values.learnableText ?? "")
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        proposed_criteria: values.proposed_criteria,
        submit,
      };
      if (editingRequest) {
        return updateRequest(editingRequest.id, payload);
      }
      return createRequest(payload);
    },
    onSuccess: (_, vars) => {
      queryClient.invalidateQueries({ queryKey: ["manager-requests"] });
      setEditingRequest(null);
      setTab("dashboard");
      setFeedbackBanner(
        vars.submit
          ? "Demande soumise à la DRH avec sa grille d'évaluation."
          : "Brouillon enregistré.",
      );
    },
  });

  function openNewForm() {
    setEditingRequest(null);
    setAiPreview(null);
    form.reset({
      title: "",
      department: "Direction Technique",
      reason: "CREATION",
      reasonContext: "",
      locationsText: "Alger",
      headcount: 1,
      target_date: "",
      missions: "",
      mustHaveText: "",
      learnableText: "",
      proposed_criteria: [
        { label: "Compétences techniques cœur", category: "TECH", weight: 50, max_score: 20 },
        { label: "Raisonnement & résolution", category: "REASONING", weight: 30, max_score: 20 },
        { label: "Communication & autonomie", category: "SOFT", weight: 20, max_score: 20 },
      ],
    });
    setTab("form");
  }

  function openEditRequest(req: RecruitmentRequest) {
    setEditingRequest(req);
    setAiPreview(null);
    form.reset({
      title: req.title,
      department: req.department,
      reason: req.reason,
      reasonContext: "",
      locationsText: req.locations.join(", "),
      headcount: req.headcount,
      target_date: req.target_date ?? "",
      missions: req.missions,
      mustHaveText: req.must_have_skills.join(", "),
      learnableText: req.learnable_skills.join(", "),
      proposed_criteria: req.proposed_criteria.map((c) => ({
        label: c.label,
        category: c.category as CriterionCategory,
        weight: c.weight,
        max_score: c.max_score,
      })),
    });
    setTab("form");
  }

  function handleAiHelp() {
    const title = form.getValues("title") || "Profil polyvalent";
    setAiPreview({
      missions: `Structuration suggérée pour "${title}" : piloter les livrables prioritaires, collaborer avec les équipes métier et documenter les processus clés.`,
      mustHave: "Autonomie, Esprit d'analyse, Maîtrise du domaine cœur",
      learnable: "Outils internes Doxa, Reporting avancé",
    });
  }

  function applyAiPreview() {
    if (!aiPreview) return;
    form.setValue("missions", aiPreview.missions, { shouldValidate: true });
    form.setValue("mustHaveText", aiPreview.mustHave, { shouldValidate: true });
    form.setValue("learnableText", aiPreview.learnable);
    setAiPreview(null);
  }

  const requests = requestsQuery.data?.items ?? [];
  const clarificationCount = requests.filter((r) => r.status === "NEEDS_CLARIFICATION").length;
  const submittedCount = requests.filter((r) => r.status === "SUBMITTED").length;
  const approvedCount = requests.filter((r) => r.status === "APPROVED").length;
  const pendingFinalCount = finalists.filter((f) => f.managerVote === "PENDING").length;

  const columns: Column<RecruitmentRequest>[] = [
    {
      key: "title",
      header: "Poste",
      sortable: true,
      sortValue: (r) => r.title,
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.title}</p>
          <p className="text-xs text-slate-500">
            {r.department} · {r.locations.join(", ")} · {r.headcount} poste(s)
          </p>
        </div>
      ),
    },
    {
      key: "reason",
      header: "Motif",
      render: (r) => <span className="text-xs text-slate-600">{REASON_LABELS[r.reason]}</span>,
    },
    {
      key: "status",
      header: "Statut",
      sortable: true,
      sortValue: (r) => r.status,
      render: (r) => <StatusBadge status={r.status} />,
    },
    {
      key: "progress",
      header: "Avancement (9 étapes)",
      render: (r) => (
        <div className="min-w-[200px]">
          <Stepper9
            compact
            currentStep={REQUEST_STEP[r.status]}
            state={
              r.status === "NEEDS_CLARIFICATION"
                ? "clarification"
                : r.status === "REFUSED"
                  ? "blocked"
                  : "normal"
            }
          />
        </div>
      ),
    },
    {
      key: "actions",
      header: "Action",
      render: (r) => (
        <Button
          type="button"
          size="sm"
          variant={r.status === "NEEDS_CLARIFICATION" ? "default" : "outline"}
          onClick={(e) => {
            e.stopPropagation();
            openEditRequest(r);
          }}
        >
          {r.status === "NEEDS_CLARIFICATION" ? "Compléter" : "Ouvrir"}
        </Button>
      ),
    },
  ];

  return (
    <AppShell title="Espace Manager">
      <div className="space-y-6">
        {/* Sub-navigation */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant={tab === "dashboard" ? "default" : "outline"}
              size="sm"
              onClick={() => setTab("dashboard")}
            >
              Mes demandes
            </Button>
            <Button
              type="button"
              variant={tab === "form" ? "default" : "outline"}
              size="sm"
              onClick={openNewForm}
            >
              <Plus className="mr-1 h-4 w-4" />
              Exprimer un besoin
            </Button>
            <Button
              type="button"
              variant={tab === "validation" ? "default" : "outline"}
              size="sm"
              onClick={() => setTab("validation")}
            >
              Dossiers & Validation finale ({pendingFinalCount})
            </Button>
          </div>
        </div>

        {feedbackBanner && (
          <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4" />
              {feedbackBanner}
            </span>
            <button
              type="button"
              onClick={() => setFeedbackBanner(null)}
              className="text-xs underline"
            >
              Fermer
            </button>
          </div>
        )}

        {tab === "dashboard" && (
          <>
            {/* KPI cards */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card className="border-amber-300 bg-amber-50/70">
                <CardContent className="p-4">
                  <p className="text-xs font-medium text-amber-800">À compléter (≠ refusée)</p>
                  <p className="mt-1 text-2xl font-bold text-amber-950">{clarificationCount}</p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs font-medium text-slate-500">En attente DRH</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">{submittedCount}</p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs font-medium text-slate-500">En cours / Approuvées</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">{approvedCount}</p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs font-medium text-slate-500">Validation finale requise</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">{pendingFinalCount}</p>
                </CardContent>
              </Card>
            </div>

            <DataTable
              data={requests}
              columns={columns}
              rowKey={(r) => r.id}
              searchPlaceholder="Rechercher un poste ou département..."
              searchValue={(r) => `${r.title} ${r.department} ${r.locations.join(" ")}`}
              isLoading={requestsQuery.isLoading}
              emptyTitle="Aucune demande de recrutement"
              emptyDescription="Cliquez sur « Exprimer un besoin » pour lancer un nouveau recrutement."
              onRowClick={openEditRequest}
            />
          </>
        )}

        {tab === "form" && (
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>
                    {editingRequest ? `Modifier : ${editingRequest.title}` : "Exprimer un besoin"}
                  </CardTitle>
                  <CardDescription>
                    Distinguez les compétences indispensables des acquérables et proposez la grille (100 %).
                  </CardDescription>
                </div>
                <Button type="button" variant="outline" size="sm" onClick={handleAiHelp}>
                  <Sparkles className="mr-1.5 h-4 w-4 text-indigo-600" />
                  Aider à structurer ce besoin
                </Button>
              </div>
            </CardHeader>

            <CardContent className="space-y-6">
              {editingRequest?.status === "NEEDS_CLARIFICATION" && (
                <div className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
                  <p className="flex items-center gap-2 font-semibold">
                    <AlertCircle className="h-4 w-4 text-amber-700" />
                    Précisions demandées par la DRH (votre demande n&apos;est pas refusée)
                  </p>
                  <p className="mt-1 text-xs text-amber-900">
                    Commentaire DRH : {editingRequest.drh_comment ?? "Merci de compléter les informations."}
                  </p>
                </div>
              )}

              {aiPreview && (
                <div className="space-y-2 rounded-lg border border-indigo-200 bg-indigo-50/70 p-4 text-xs">
                  <p className="font-semibold text-indigo-950">
                    Suggestion IA (prévisualisation — cliquez Appliquer pour remplir le formulaire)
                  </p>
                  <p>
                    <strong>Missions :</strong> {aiPreview.missions}
                  </p>
                  <p>
                    <strong>Indispensables :</strong> {aiPreview.mustHave}
                  </p>
                  <p>
                    <strong>Acquérables :</strong> {aiPreview.learnable}
                  </p>
                  <div className="flex gap-2 pt-1">
                    <Button type="button" size="sm" onClick={applyAiPreview}>
                      Appliquer
                    </Button>
                    <Button type="button" size="sm" variant="ghost" onClick={() => setAiPreview(null)}>
                      Ignorer
                    </Button>
                  </div>
                </div>
              )}

              <form
                onSubmit={form.handleSubmit((values) =>
                  saveMutation.mutate({ values, submit: true }),
                )}
                className="space-y-5"
              >
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="title">Intitulé du poste *</Label>
                    <Input id="title" placeholder="Ex. Développeur Full-Stack" {...form.register("title")} />
                    {form.formState.errors.title && (
                      <p className="text-xs text-red-600">{form.formState.errors.title.message}</p>
                    )}
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="department">Département *</Label>
                    <Input id="department" {...form.register("department")} />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="reason">Motif *</Label>
                    <select
                      id="reason"
                      {...form.register("reason")}
                      className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                    >
                      <option value="CREATION">Création de poste</option>
                      <option value="DEPARTURE">Départ / Remplacement</option>
                      <option value="WORKLOAD">Hausse d&apos;activité</option>
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="headcount">Nombre de postes *</Label>
                    <Input
                      id="headcount"
                      type="number"
                      min={1}
                      {...form.register("headcount", { valueAsNumber: true })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="target_date">Échéance souhaitée</Label>
                    <Input id="target_date" type="date" {...form.register("target_date")} />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="reasonContext">
                      {watchedReason === "DEPARTURE"
                        ? "Personne remplacée (optionnel)"
                        : watchedReason === "WORKLOAD"
                          ? "Contexte de charge"
                          : "Nouvelle activité / projet"}
                    </Label>
                    <Input
                      id="reasonContext"
                      placeholder="Précision contextuelle..."
                      {...form.register("reasonContext")}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="locationsText">Lieu(x) (séparés par des virgules) *</Label>
                    <Input id="locationsText" placeholder="Oran, Tlemcen" {...form.register("locationsText")} />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="missions">Missions principales *</Label>
                  <Textarea id="missions" rows={3} {...form.register("missions")} />
                  {form.formState.errors.missions && (
                    <p className="text-xs text-red-600">{form.formState.errors.missions.message}</p>
                  )}
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="mustHaveText">
                      Compétences indispensables (bloquantes, séparées par virgule) *
                    </Label>
                    <Input
                      id="mustHaveText"
                      placeholder="SQL, Power BI, Français"
                      {...form.register("mustHaveText")}
                    />
                    {form.formState.errors.mustHaveText && (
                      <p className="text-xs text-red-600">
                        {form.formState.errors.mustHaveText.message}
                      </p>
                    )}
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="learnableText">
                      Compétences acquérables après recrutement (virgule)
                    </Label>
                    <Input
                      id="learnableText"
                      placeholder="CRM interne, Outil métier"
                      {...form.register("learnableText")}
                    />
                  </div>
                </div>

                {/* Proposed Evaluation Grid */}
                <div className="space-y-3 rounded-xl border bg-slate-50/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold">
                        Proposition de grille d&apos;évaluation (sera figée par la DRH)
                      </h3>
                      <p className="text-xs text-slate-500">
                        La somme des pondérations doit être exactement de 100 %.
                      </p>
                    </div>
                    <Badge
                      variant="outline"
                      className={
                        totalWeight === 100
                          ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                          : "border-red-300 bg-red-50 text-red-800"
                      }
                    >
                      Total : {totalWeight} %
                    </Badge>
                  </div>

                  <div className="space-y-2">
                    {fields.map((field, index) => (
                      <div key={field.id} className="grid gap-2 sm:grid-cols-12">
                        <Input
                          className="sm:col-span-5"
                          placeholder="Critère"
                          {...form.register(`proposed_criteria.${index}.label`)}
                        />
                        <select
                          className="h-9 rounded-md border border-input bg-background px-2 text-xs sm:col-span-3"
                          {...form.register(`proposed_criteria.${index}.category`)}
                        >
                          <option value="TECH">Technique</option>
                          <option value="REASONING">Raisonnement</option>
                          <option value="SOFT">Savoir-être</option>
                          <option value="MUST_HAVE">Indispensable</option>
                        </select>
                        <Input
                          type="number"
                          min={1}
                          max={100}
                          className="sm:col-span-2"
                          placeholder="Poids %"
                          {...form.register(`proposed_criteria.${index}.weight`, {
                            valueAsNumber: true,
                          })}
                        />
                        <div className="flex items-center gap-1 sm:col-span-2">
                          <Input
                            type="number"
                            min={1}
                            max={100}
                            placeholder="/20"
                            {...form.register(`proposed_criteria.${index}.max_score`, {
                              valueAsNumber: true,
                            })}
                          />
                          {fields.length > 1 && (
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => remove(index)}
                              aria-label="Supprimer critère"
                            >
                              <Trash2 className="h-4 w-4 text-red-600" />
                            </Button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>

                  {form.formState.errors.proposed_criteria?.message && (
                    <p className="text-xs text-red-600">
                      {form.formState.errors.proposed_criteria.message}
                    </p>
                  )}

                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      append({ label: "", category: "TECH", weight: 10, max_score: 20 })
                    }
                  >
                    <Plus className="mr-1 h-3.5 w-3.5" />
                    Ajouter un critère
                  </Button>
                </div>

                <div className="flex flex-wrap justify-end gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      const vals = form.getValues();
                      saveMutation.mutate({ values: vals, submit: false });
                    }}
                  >
                    Enregistrer brouillon
                  </Button>
                  <Button type="submit" disabled={saveMutation.isPending}>
                    {editingRequest?.status === "NEEDS_CLARIFICATION"
                      ? "Compléter et renvoyer à la DRH"
                      : "Soumettre à la DRH"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}

        {tab === "validation" && (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Avis optionnel sur dossiers présélectionnés</CardTitle>
                <CardDescription>
                  Lorsque le recruteur sollicite votre avis avant entretien.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-medium">Sarah Boudiaf — Analyste Données Bancaires</p>
                  <p className="text-xs text-slate-500">
                    Présélectionnée par le recruteur · Sollicitation d&apos;avis Manager
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {(["FAVORABLE", "NEUTRAL", "RESERVATIONS"] as ManagerStance[]).map((stance) => (
                    <Button
                      key={stance}
                      type="button"
                      size="sm"
                      variant={opinionSent["sarah"] === stance ? "default" : "outline"}
                      onClick={() => setOpinionSent((prev) => ({ ...prev, sarah: stance }))}
                    >
                      {stance === "FAVORABLE"
                        ? "Favorable"
                        : stance === "NEUTRAL"
                          ? "Neutre"
                          : "Réserves"}
                    </Button>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Double validation finale (Étape 9)</CardTitle>
                <CardDescription className="text-amber-800">
                  Votre accord seul ne clôture pas le recrutement : validation conjointe requise avec la DRH.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {finalists.map((item) => (
                  <div key={item.id} className="space-y-3 rounded-xl border p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-slate-900">{item.candidateName}</p>
                        <p className="text-xs text-slate-500">{item.offerTitle}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-slate-500">Vote DRH :</span>
                        <StatusBadge status={item.drhVote} />
                        <span className="text-xs text-slate-500">Votre vote :</span>
                        <StatusBadge status={item.managerVote} />
                      </div>
                    </div>

                    <ScoreCard officialScore={item.officialScore} hasDivergence={item.hasDivergence} />

                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        onClick={() =>
                          setFinalists((prev) =>
                            prev.map((f) => (f.id === item.id ? { ...f, managerVote: "APPROVE" } : f)),
                          )
                        }
                      >
                        Approuver
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="destructive"
                        onClick={() =>
                          setFinalists((prev) =>
                            prev.map((f) => (f.id === item.id ? { ...f, managerVote: "REJECT" } : f)),
                          )
                        }
                      >
                        Ne pas retenir
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setFinalists((prev) =>
                            prev.map((f) =>
                              f.id === item.id ? { ...f, managerVote: "REQUEST_COMPLEMENT" } : f,
                            ),
                          )
                        }
                      >
                        Demander un complément
                      </Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}
