import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFieldArray, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  CheckCircle2,
  Clock,
  HelpCircle,
  Plus,
  Sparkles,
  Trash2,
  TrendingUp,
} from "lucide-react";
import { z } from "zod";
import type {
  CriterionCategory,
  ManagerStance,
  RequestReason,
  RequestStatus,
} from "@/api/enums";
import { draftNeed, isMockAi } from "@/api/ai";
import { listFinalists, voteFinalDecision, type Finalist } from "@/api/decisions";
import { createRequest, listRequests, updateRequest } from "@/api/requests";
import type { RecruitmentRequest } from "@/api/types";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { MockAiNotice } from "@/components/MockAiNotice";
import { ScoreCard } from "@/components/ScoreCard";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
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
  NEEDS_CLARIFICATION: 2,
  APPROVED: 9,
  REFUSED: 2,
};

const REASON_LABELS: Record<RequestReason, string> = {
  DEPARTURE: "Départ",
  CREATION: "Création de poste",
  WORKLOAD: "Hausse d'activité",
};

const VOTE_LABELS = {
  APPROVE: "Approuver",
  REJECT: "Ne pas retenir",
  REQUEST_COMPLEMENT: "Demander un complément",
} as const;
type ManagerVote = keyof typeof VOTE_LABELS;

export function ManagerPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"dashboard" | "form" | "validation">("dashboard");
  const [editingRequest, setEditingRequest] = useState<RecruitmentRequest | null>(null);
  const [aiPreview, setAiPreview] = useState<{
    missions: string;
    mustHave: string;
    learnable: string;
  } | null>(null);
  const [voteModal, setVoteModal] = useState<{ finalist: Finalist; vote: ManagerVote } | null>(null);
  const [opinionSent, setOpinionSent] = useState<Record<string, ManagerStance>>({});
  const [feedbackBanner, setFeedbackBanner] = useState<string | null>(null);

  const requestsQuery = useQuery({
    queryKey: ["manager-requests"],
    queryFn: () => listRequests(),
  });

  const finalistsQuery = useQuery({
    queryKey: ["manager-finalists"],
    queryFn: listFinalists,
  });
  const finalists = finalistsQuery.data ?? [];

  const voteMutation = useMutation({
    mutationFn: ({ id, vote, comment }: { id: string; vote: ManagerVote; comment: string }) =>
      voteFinalDecision(id, vote, comment),
    onSuccess: (decision) => {
      queryClient.invalidateQueries({ queryKey: ["manager-finalists"] });
      setVoteModal(null);
      setFeedbackBanner(
        {
          SELECTED: "Décision finale : candidat retenu, avec l'accord de la DRH.",
          NOT_SELECTED: "Décision finale : candidat non retenu, avec l'accord de la DRH.",
          COMPLEMENT: "Complément demandé. Les deux votes sont remis à zéro.",
        }[decision.final_outcome] ?? "Vote enregistré. La décision attend l'accord de la DRH.",
      );
    },
  });

  const form = useForm<RequestFormValues>({
    resolver: zodResolver(requestSchema),
    defaultValues: {
      title: "",
      department: "Direction Ingénierie",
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
      department: "Direction Ingénierie",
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

  const aiHelpMutation = useMutation({
    mutationFn: draftNeed,
    onSuccess: (draft) =>
      setAiPreview({
        missions: draft.missions.join("\n"),
        mustHave: draft.must_have_skills.join(", "),
        learnable: draft.learnable_skills.join(", "),
      }),
  });

  function handleAiHelp() {
    const { title, missions, mustHaveText, learnableText } = form.getValues();
    const need = [
      title && `Poste : ${title}`,
      missions && `Missions : ${missions}`,
      mustHaveText && `Compétences indispensables : ${mustHaveText}`,
      learnableText && `Compétences à acquérir : ${learnableText}`,
    ].filter(Boolean);
    if (need.length === 0) {
      form.setError("title", { message: "Indiquez au moins l'intitulé du poste." });
      return;
    }
    setAiPreview(null);
    aiHelpMutation.mutate(need.join("\n"));
  }

  function applyAiPreview() {
    if (!aiPreview) return;
    form.setValue("missions", aiPreview.missions, { shouldValidate: true });
    form.setValue("mustHaveText", aiPreview.mustHave, { shouldValidate: true });
    form.setValue("learnableText", aiPreview.learnable);
    setAiPreview(null);
  }

  function handleNavSelect(key: string) {
    if (key === "form") {
      openNewForm();
    } else if (key === "dashboard" || key === "validation") {
      setTab(key);
    }
  }

  const requests = requestsQuery.data?.items ?? [];
  const clarificationReq = requests.find((r) => r.status === "NEEDS_CLARIFICATION");
  const clarificationCount = requests.filter((r) => r.status === "NEEDS_CLARIFICATION").length;
  const submittedCount = requests.filter((r) => r.status === "SUBMITTED").length;
  const approvedCount = requests.filter((r) => r.status === "APPROVED").length;
  const pendingFinalCount = finalists.filter((f) => f.manager_vote === "PENDING" && !f.status.startsWith("FINAL_")).length;

  return (
    <AppShell
      title="Espace Manager"
      breadcrumbSection="Espace Manager"
      activeNavKey={tab}
      onNavSelect={handleNavSelect}
    >
      <div className="space-y-6">
        {feedbackBanner && (
          <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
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
          <div className="space-y-6">
            {/* Header row matching Figma 129:4604 */}
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                  ESPACE MANAGER · PILOTAGE
                </p>
                <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                  Mes demandes
                </h1>
                <p className="text-sm text-[#5b6b7a]">
                  Suivez l&apos;avancement de vos besoins en recrutement et répondez aux demandes de
                  précisions de la DRH.
                </p>
              </div>
              <Button
                type="button"
                onClick={openNewForm}
                className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
              >
                <Plus className="mr-1.5 h-4 w-4" />
                Exprimer un besoin
              </Button>
            </div>

            {/* Clarification banner */}
            {clarificationReq && (
              <div className="flex flex-col gap-3 rounded-2xl border border-[#f4d078] bg-[#fef7e0] p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-start gap-3">
                  <HelpCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#b45309]" />
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-[#78350f]">
                        Précisions demandées · {clarificationReq.title}
                      </p>
                      <span className="rounded-full border border-[#f4d078] bg-white/80 px-2 py-0.5 text-[11px] font-medium text-[#92400e]">
                        Précisions demandées ≠ refusée
                      </span>
                    </div>
                    <p className="text-xs text-[#92400e]">
                      Commentaire DRH : «{" "}
                      {clarificationReq.drh_comment ?? "Merci de compléter votre besoin."} »
                    </p>
                  </div>
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => openEditRequest(clarificationReq)}
                  className="shrink-0 rounded-lg bg-[#1e5a6e] text-white hover:bg-[#164656]"
                >
                  Compléter et renvoyer
                </Button>
              </div>
            )}

            {/* 4 KPI cards matching Figma */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card className="rounded-2xl border-[#f4d078] bg-[#fefaf0]">
                <CardContent className="space-y-1 p-4">
                  <div className="flex items-center justify-between text-xs font-medium text-[#92400e]">
                    <span>À compléter</span>
                    <HelpCircle className="h-4 w-4 text-[#d97706]" />
                  </div>
                  <p className="text-2xl font-bold text-[#0d2b45]">{clarificationCount}</p>
                  <p className="text-[11px] text-[#92400e]">Action attendue de votre part</p>
                </CardContent>
              </Card>

              <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardContent className="space-y-1 p-4">
                  <div className="flex items-center justify-between text-xs font-medium text-[#5b6b7a]">
                    <span>En attente DRH</span>
                    <Clock className="h-4 w-4 text-[#1e5a6e]" />
                  </div>
                  <p className="text-2xl font-bold text-[#0d2b45]">{submittedCount}</p>
                  <p className="text-[11px] text-[#5b6b7a]">Examen de la grille en cours</p>
                </CardContent>
              </Card>

              <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardContent className="space-y-1 p-4">
                  <div className="flex items-center justify-between text-xs font-medium text-[#5b6b7a]">
                    <span>En cours</span>
                    <TrendingUp className="h-4 w-4 text-[#0d2b45]" />
                  </div>
                  <p className="text-2xl font-bold text-[#0d2b45]">{approvedCount}</p>
                  <p className="text-[11px] text-[#5b6b7a]">Campagnes actives</p>
                </CardContent>
              </Card>

              <Card
                onClick={() => setTab("validation")}
                className="cursor-pointer rounded-2xl border-[#e2e8f0] bg-white transition-colors hover:border-[#1e5a6e]/40"
              >
                <CardContent className="space-y-1 p-4">
                  <div className="flex items-center justify-between text-xs font-medium text-[#5b6b7a]">
                    <span>Validation finale requise</span>
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  </div>
                  <p className="text-2xl font-bold text-[#0d2b45]">{pendingFinalCount}</p>
                  <p className="text-[11px] font-medium text-[#1e5a6e]">
                    Ouvrir la validation conjointe
                  </p>
                </CardContent>
              </Card>
            </div>

            {/* 9-step tracking list */}
            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardHeader className="pb-3">
                <CardTitle className="text-base font-semibold text-[#0d2b45]">
                  Suivi des demandes (stepper 9 étapes)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {requestsQuery.isLoading ? (
                  <LoadingState />
                ) : requestsQuery.isError ? (
                  <ErrorState onRetry={() => requestsQuery.refetch()} />
                ) : requests.length === 0 ? (
                  <EmptyState
                    title="Aucune demande de recrutement"
                    description="Cliquez sur « Exprimer un besoin » pour lancer un nouveau recrutement."
                  />
                ) : (
                  requests.map((req) => {
                    const stepState =
                      req.status === "NEEDS_CLARIFICATION"
                        ? "clarification"
                        : req.status === "REFUSED"
                          ? "blocked"
                          : "normal";
                    return (
                      <div
                        key={req.id}
                        className={`space-y-3 rounded-xl border p-4 ${
                          req.status === "NEEDS_CLARIFICATION"
                            ? "border-[#f4d078] bg-[#fefcf5]"
                            : "border-[#e2e8f0] bg-white"
                        }`}
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-[#0d2b45]">{req.title}</p>
                            <p className="text-xs text-[#5b6b7a]">
                              {REASON_LABELS[req.reason]} · {req.locations.join(" / ")} ·{" "}
                              {req.headcount} poste(s)
                              {req.target_date
                                ? ` · Échéance : ${new Date(req.target_date).toLocaleDateString("fr-FR")}`
                                : ""}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={req.status} />
                            <Button
                              type="button"
                              size="sm"
                              variant={req.status === "NEEDS_CLARIFICATION" ? "default" : "outline"}
                              onClick={() => openEditRequest(req)}
                              className={
                                req.status === "NEEDS_CLARIFICATION"
                                  ? "rounded-lg bg-[#1e5a6e] text-white hover:bg-[#164656]"
                                  : "rounded-lg border-[#e2e8f0]"
                              }
                            >
                              {req.status === "NEEDS_CLARIFICATION"
                                ? "Compléter et renvoyer"
                                : "Ouvrir"}
                            </Button>
                          </div>
                        </div>

                        <Stepper9 currentStep={REQUEST_STEP[req.status]} state={stepState} />
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {tab === "form" && (
          <Card className="rounded-2xl border-[#e2e8f0] bg-white">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                    ESPACE MANAGER · ÉTAPE 1
                  </p>
                  <CardTitle className="mt-0.5 text-xl text-[#0d2b45]">
                    {editingRequest ? `Modifier : ${editingRequest.title}` : "Exprimer un besoin"}
                  </CardTitle>
                  <CardDescription className="text-[#5b6b7a]">
                    Distinguez les compétences indispensables des acquérables et proposez la grille
                    (100 %).
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleAiHelp}
                  className="rounded-lg border-[#e2e8f0] text-[#1e5a6e]"
                >
                  <Sparkles className="mr-1.5 h-4 w-4" />
                  {aiHelpMutation.isPending ? "Analyse en cours…" : "Aider à structurer ce besoin"}
                </Button>
              </div>
            </CardHeader>

            <CardContent className="space-y-6">
              {editingRequest?.status === "NEEDS_CLARIFICATION" && (
                <div className="rounded-xl border border-[#f4d078] bg-[#fef7e0] p-4 text-sm text-[#78350f]">
                  <p className="flex items-center gap-2 font-semibold">
                    <HelpCircle className="h-4 w-4 text-[#d97706]" />
                    Précisions demandées par la DRH (votre demande n&apos;est pas refusée)
                  </p>
                  <p className="mt-1 text-xs text-[#92400e]">
                    Commentaire DRH :{" "}
                    {editingRequest.drh_comment ?? "Merci de compléter les informations."}
                  </p>
                </div>
              )}

              {aiHelpMutation.isError && (
                <p role="alert" className="text-sm text-red-700">
                  Aide IA indisponible : {aiHelpMutation.error.message}
                </p>
              )}

              {aiPreview && (
                <div className="space-y-2 rounded-xl border border-[#1e5a6e]/25 bg-[#eef3f7] p-4 text-xs">
                  <p className="font-semibold text-[#0d2b45]">
                    Suggestion IA (prévisualisation — cliquez Appliquer pour remplir le formulaire)
                  </p>
                  <MockAiNotice />
                  <p className="whitespace-pre-line">
                    <strong>Missions :</strong> {aiPreview.missions}
                  </p>
                  <p>
                    <strong>Indispensables :</strong> {aiPreview.mustHave}
                  </p>
                  <p>
                    <strong>Acquérables :</strong> {aiPreview.learnable}
                  </p>
                  <div className="flex gap-2 pt-1">
                    <Button
                      type="button"
                      size="sm"
                      onClick={applyAiPreview}
                      className="bg-[#1e5a6e] text-white hover:bg-[#164656]"
                    >
                      Appliquer
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => setAiPreview(null)}
                    >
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
                    <Input
                      id="title"
                      placeholder="Ex. Développeur Full-Stack"
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("title")}
                    />
                    {form.formState.errors.title && (
                      <p className="text-xs text-red-600">{form.formState.errors.title.message}</p>
                    )}
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="department">Département *</Label>
                    <Input
                      id="department"
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("department")}
                    />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="reason">Motif *</Label>
                    <select
                      id="reason"
                      {...form.register("reason")}
                      className="flex h-10 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-sm"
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
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("headcount", { valueAsNumber: true })}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="target_date">Échéance souhaitée</Label>
                    <Input
                      id="target_date"
                      type="date"
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("target_date")}
                    />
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
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("reasonContext")}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="locationsText">Lieu(x) (séparés par des virgules) *</Label>
                    <Input
                      id="locationsText"
                      placeholder="Oran, Tlemcen"
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("locationsText")}
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="missions">Missions principales *</Label>
                  <Textarea
                    id="missions"
                    rows={3}
                    className="rounded-xl bg-[#f7f9fb]"
                    {...form.register("missions")}
                  />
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
                      className="rounded-xl bg-[#f7f9fb]"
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
                      className="rounded-xl bg-[#f7f9fb]"
                      {...form.register("learnableText")}
                    />
                  </div>
                </div>

                <div className="space-y-3 rounded-2xl border border-[#e2e8f0] bg-[#f7f9fb] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-[#0d2b45]">
                        Proposition de grille d&apos;évaluation (sera figée par la DRH)
                      </h3>
                      <p className="text-xs text-[#5b6b7a]">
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
                          className="bg-white sm:col-span-5"
                          placeholder="Critère"
                          {...form.register(`proposed_criteria.${index}.label`)}
                        />
                        <select
                          className="h-9 rounded-md border border-[#e2e8f0] bg-white px-2 text-xs sm:col-span-3"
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
                          className="bg-white sm:col-span-2"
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
                            className="bg-white"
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
                    className="bg-white"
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
                  <Button
                    type="submit"
                    disabled={saveMutation.isPending}
                    className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                  >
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
            <div className="space-y-1">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                ESPACE MANAGER · ÉTAPE 9
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                Dossiers & Validation finale
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Votre accord seul ne clôture pas le recrutement : validation conjointe requise avec
                la DRH.
              </p>
            </div>

            {/* Démo seulement : cette carte n'est pas encore reliée au Backend. */}
            {isMockAi() && (
              <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardHeader>
                  <CardTitle className="text-base">
                    Avis optionnel sur dossiers présélectionnés
                  </CardTitle>
                  <CardDescription>
                    Lorsque le recruteur sollicite votre avis avant entretien.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium text-[#0d2b45]">
                      Sarah Boudiaf — Analyste Données Bancaires
                    </p>
                    <p className="text-xs text-[#5b6b7a]">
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
                        className={
                          opinionSent["sarah"] === stance
                            ? "bg-[#1e5a6e] text-white"
                            : "border-[#e2e8f0]"
                        }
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
            )}

            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardHeader>
                <CardTitle className="text-base">Double validation finale</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {finalistsQuery.isPending && <LoadingState label="Chargement des dossiers..." />}
                {finalistsQuery.isError && (
                  <ErrorState
                    message={finalistsQuery.error.message}
                    onRetry={() => finalistsQuery.refetch()}
                  />
                )}
                {finalistsQuery.isSuccess && finalists.length === 0 && (
                  <EmptyState title="Aucun dossier transmis par le recruteur" />
                )}
                {finalists.map((item) => (
                  <div
                    key={item.application_id}
                    className="space-y-3 rounded-xl border border-[#e2e8f0] p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-[#0d2b45]">{item.candidate_name}</p>
                        <p className="text-xs text-[#5b6b7a]">{item.offer_title}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-[#5b6b7a]">Vote DRH :</span>
                        <StatusBadge status={item.drh_vote} />
                        <span className="text-xs text-[#5b6b7a]">Votre vote :</span>
                        <StatusBadge status={item.manager_vote} />
                      </div>
                    </div>

                    <ScoreCard
                      officialScore={item.official_score}
                      scoreSpread={item.score_spread}
                      hasDivergence={item.has_divergence}
                      divergenceReasons={item.divergence_reasons}
                    />

                    {item.status.startsWith("FINAL_") ? (
                      <StatusBadge status={item.status} />
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {(Object.keys(VOTE_LABELS) as ManagerVote[]).map((vote) => (
                          <Button
                            key={vote}
                            type="button"
                            size="sm"
                            variant={
                              vote === "APPROVE"
                                ? "default"
                                : vote === "REJECT"
                                  ? "destructive"
                                  : "outline"
                            }
                            onClick={() => {
                              voteMutation.reset();
                              setVoteModal({ finalist: item, vote });
                            }}
                          >
                            {VOTE_LABELS[vote]}
                          </Button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        )}
      </div>

      <ConfirmModal
        open={Boolean(voteModal)}
        onOpenChange={(open) => !open && setVoteModal(null)}
        title={
          voteModal
            ? `${VOTE_LABELS[voteModal.vote]} — ${voteModal.finalist.candidate_name}`
            : "Votre vote"
        }
        description="Votre vote est journalisé. La décision n'est finale qu'avec l'accord de la DRH."
        confirmLabel="Enregistrer mon vote"
        requireReason
        isLoading={voteMutation.isPending}
        onConfirm={(comment) =>
          voteModal &&
          voteMutation.mutate({
            id: voteModal.finalist.application_id,
            vote: voteModal.vote,
            comment,
          })
        }
      >
        {voteMutation.isError && (
          <p role="alert" className="text-sm text-red-700">
            Vote non enregistré : {voteMutation.error.message}
          </p>
        )}
      </ConfirmModal>
    </AppShell>
  );
}
