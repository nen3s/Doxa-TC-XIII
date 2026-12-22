import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Calendar, CheckCircle2, Clock, Lock, Sparkles, UserX } from "lucide-react";
import { ApiError } from "@/api/client";
import type { Recommendation } from "@/api/enums";
import {
  getEvaluationDossier,
  upsertEvaluation,
  type EvaluationDossier,
} from "@/api/evaluations";
import { listInterviews, markMyUnavailability } from "@/api/interviews";
import type { Interview } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { INTERVIEW_TYPE_LABELS, StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

/** Grille figée d'un entretien. Le score officiel est calculé par le Backend, jamais ici. */
function EvaluationForm({
  interview,
  dossier,
  onSaved,
}: {
  interview: Interview;
  dossier: EvaluationDossier;
  onSaved: (message: string) => void;
}) {
  const queryClient = useQueryClient();
  const saved = dossier.evaluation;
  const [scores, setScores] = useState<Record<string, string>>(() =>
    Object.fromEntries((saved?.scores ?? []).map((s) => [s.criterion_id, String(s.score)])),
  );
  const [overallComment, setOverallComment] = useState(saved?.overall_comment ?? "");
  const [recommendation, setRecommendation] = useState<Recommendation | "">(
    saved?.recommendation ?? "",
  );

  const isValid = (value: string | undefined, max: number) =>
    value !== undefined && value !== "" && Number(value) >= 0 && Number(value) <= max;
  const filled = dossier.criteria.filter((c) => (scores[c.id] ?? "") !== "");
  const canSave = filled.length > 0 && filled.every((c) => isValid(scores[c.id], c.max_score));
  const interviewHeld = interview.status === "CONFIRMED" || interview.status === "COMPLETED";
  const canSubmit =
    canSave &&
    filled.length === dossier.criteria.length &&
    overallComment.trim() !== "" &&
    recommendation !== "" &&
    interviewHeld;

  const saveMutation = useMutation({
    mutationFn: (submit: boolean) =>
      upsertEvaluation(interview.id, {
        submit,
        overall_comment: overallComment.trim() || null,
        recommendation: recommendation || null,
        scores: filled.map((c) => ({ criterion_id: c.id, score: Number(scores[c.id]) })),
      }),
    onSuccess: (_, submit) => {
      queryClient.invalidateQueries({ queryKey: ["op-eval-dossier", interview.id] });
      queryClient.invalidateQueries({ queryKey: ["op-eval-interviews"] });
      onSaved(submit ? "Grille d'évaluation soumise avec succès." : "Brouillon enregistré.");
    },
  });

  return (
    <CardContent className="space-y-4">
      {saved?.status === "SUBMITTED" && (
        <p className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          Évaluation déjà soumise. Une nouvelle soumission la remplace.
        </p>
      )}
      {dossier.criteria.map((c) => (
        <div
          key={c.id}
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e2e8f0] p-4"
        >
          <Label htmlFor={`score-${c.id}`} className="text-sm font-medium text-[#0d2b45]">
            {c.label} ({c.weight} %)
          </Label>
          <div className="flex items-center gap-2 text-xs text-[#5b6b7a]">
            <Input
              id={`score-${c.id}`}
              type="number"
              min={0}
              max={c.max_score}
              step="0.5"
              value={scores[c.id] ?? ""}
              aria-invalid={(scores[c.id] ?? "") !== "" && !isValid(scores[c.id], c.max_score)}
              onChange={(e) => setScores((prev) => ({ ...prev, [c.id]: e.target.value }))}
              className="h-8 w-20 rounded-lg bg-[#f7f9fb] text-center text-xs font-semibold"
            />
            / {c.max_score}
          </div>
        </div>
      ))}

      <div className="space-y-1.5">
        <Label htmlFor="overall-comment" className="text-xs font-semibold text-[#0d2b45]">
          Observations libres
        </Label>
        <Textarea
          id="overall-comment"
          rows={3}
          value={overallComment}
          onChange={(e) => setOverallComment(e.target.value)}
          className="rounded-xl bg-[#f7f9fb] text-sm"
        />
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="recommendation" className="text-xs font-semibold text-[#0d2b45]">
          Appréciation globale
        </Label>
        <select
          id="recommendation"
          value={recommendation}
          onChange={(e) => setRecommendation(e.target.value as Recommendation | "")}
          className="flex h-10 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-sm"
        >
          <option value="">Choisir…</option>
          <option value="STRONG_YES">Très favorable</option>
          <option value="YES">Favorable</option>
          <option value="MAYBE">Mitigé</option>
          <option value="NO">Défavorable</option>
        </select>
      </div>

      {!canSubmit && (
        <p className="text-xs text-[#5b6b7a]">
          {interviewHeld
            ? "Pour soumettre : une note par critère, une observation et une appréciation."
            : "La soumission s'ouvre quand le candidat a confirmé son créneau."}
        </p>
      )}
      {saveMutation.isError && (
        <p role="alert" className="text-sm text-red-700">
          Enregistrement impossible : {saveMutation.error.message}
        </p>
      )}

      <div className="flex flex-wrap justify-end gap-2 pt-2">
        <Button
          type="button"
          variant="outline"
          disabled={!canSave || saved?.status === "SUBMITTED" || saveMutation.isPending}
          onClick={() => saveMutation.mutate(false)}
          className="rounded-xl border-[#e2e8f0]"
        >
          Enregistrer brouillon
        </Button>
        <Button
          type="button"
          onClick={() => saveMutation.mutate(true)}
          disabled={!canSubmit || saveMutation.isPending}
          className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
        >
          Soumettre l&apos;évaluation
        </Button>
      </div>
    </CardContent>
  );
}

export function OperationalEvaluatorPage() {
  const queryClient = useQueryClient();
  const [navTab, setNavTab] = useState<"agenda" | "dossier">("agenda");
  const [dossierTab, setDossierTab] = useState<"skills" | "cv" | "requirements">("skills");
  const [unavailOpen, setUnavailOpen] = useState(false);
  const [simulateClosed, setSimulateClosed] = useState(false);
  const [selectedId, setSelectedId] = useState<string>();
  const [period, setPeriod] = useState({ start: "", end: "" });
  const [unavailError, setUnavailError] = useState<string | null>(null);
  const { user } = useAuth();
  const [banner, setBanner] = useState<string | null>(null);

  const interviewsQuery = useQuery({
    queryKey: ["op-eval-interviews"],
    queryFn: () => listInterviews(),
  });

  // Les entretiens reprogrammés ou annulés ont été remplacés : il n'y a plus rien à y noter.
  const interviews = (interviewsQuery.data ?? []).filter(
    (iv) => iv.status !== "RESCHEDULED" && iv.status !== "CANCELLED_EVALUATOR",
  );
  const selected = interviews.find((iv) => iv.id === selectedId) ?? interviews[0];

  const dossierQuery = useQuery({
    queryKey: ["op-eval-dossier", selected?.id],
    queryFn: () => getEvaluationDossier(selected!),
    enabled: navTab === "dossier" && Boolean(selected),
    retry: false,
  });
  const dossier = dossierQuery.data;
  const suggestedQuestions = dossier?.evaluation?.ai_suggested_questions ?? [];
  const accessRevoked =
    dossierQuery.error instanceof ApiError &&
    dossierQuery.error.code === "OFFER_CLOSED_ACCESS_REVOKED";

  if (simulateClosed || accessRevoked) {
    return (
      <AppShell
        title="Espace Évaluateur opérationnel"
        breadcrumbSection="Espace Évaluateur opérationnel"
        activeNavKey="dossier"
        onNavSelect={(k) => {
          setSimulateClosed(false);
          setNavTab(k as "agenda" | "dossier");
        }}
      >
        {/* Figma 137:2 — Accès révoqué — Offre clôturée */}
        <div className="flex min-h-[65vh] items-center justify-center p-4">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-[#f4d078]/70 bg-white p-8 text-center shadow-xs">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-[#eef3f7] text-[#0d2b45]">
              <Lock className="h-5 w-5" />
            </div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
              Accès révoqué — Offre clôturée
            </h1>
            <p className="text-sm leading-relaxed text-[#5b6b7a]">
              Le recruteur a clôturé cette offre. L&apos;accès aux candidatures et aux dossiers
              d&apos;évaluation associés est terminé.
            </p>
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setSimulateClosed(false);
                setSelectedId(undefined);
                setNavTab("agenda");
              }}
              className="rounded-xl border-[#e2e8f0] text-[#0d2b45]"
            >
              <ArrowLeft className="mr-1.5 h-4 w-4" />
              Retour à mes entretiens
            </Button>
          </div>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Espace Évaluateur"
      breadcrumbSection="Espace Évaluateur"
      activeNavKey={navTab}
      onNavSelect={(k) => setNavTab(k as "agenda" | "dossier")}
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

        {/* VIEW 1: AGENDA DE MES ENTRETIENS (Figma 137:213) */}
        {navTab === "agenda" && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                  ÉVALUATION TECHNIQUE · PLANNING
                </p>
                <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                  Agenda de mes entretiens
                </h1>
                <p className="text-sm text-[#5b6b7a]">
                  Vos entretiens techniques assignés et gestion de vos indisponibilités.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setUnavailOpen(true)}
                  className="rounded-xl border-[#e2e8f0] bg-white text-[#0d2b45]"
                >
                  <UserX className="mr-1.5 h-4 w-4 text-amber-600" />
                  Signaler une indisponibilité
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setSimulateClosed(true)}
                  className="text-xs text-[#5b6b7a]"
                >
                  <Lock className="mr-1 h-3.5 w-3.5" />
                  Aperçu offre clôturée
                </Button>
              </div>
            </div>

            <div className="space-y-3">
              {interviewsQuery.isPending && <LoadingState label="Chargement de vos entretiens..." />}
              {interviewsQuery.isError && (
                <ErrorState
                  message={interviewsQuery.error.message}
                  onRetry={() => interviewsQuery.refetch()}
                />
              )}
              {interviewsQuery.isSuccess && interviews.length === 0 && (
                <EmptyState title="Aucun entretien à venir" />
              )}
              {interviews.map((iv) => (
                <Card key={iv.id} className="rounded-2xl border-[#e2e8f0] bg-white">
                  <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="space-y-1.5">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-cyan-50 px-2.5 py-0.5 text-xs font-medium text-cyan-800">
                        <Calendar className="h-3 w-3" />
                        {INTERVIEW_TYPE_LABELS[iv.interview_type]} ·{" "}
                        {iv.start_at
                          ? new Date(iv.start_at).toLocaleString("fr-FR", {
                              weekday: "short",
                              day: "numeric",
                              month: "short",
                              hour: "2-digit",
                              minute: "2-digit",
                            })
                          : "À confirmer"}
                      </span>
                      <p className="text-base font-semibold text-[#0d2b45]">
                        {iv.candidate_name ?? "Candidat"} — {iv.offer_title ?? "Offre"}
                      </p>
                      <p className="text-xs text-[#5b6b7a]">
                        Compétences assignées :{" "}
                        {iv.evaluators
                          .filter((e) => e.evaluator_id === user?.id)
                          .flatMap((e) => e.assigned_skills)
                          .join(" · ") || "—"}
                      </p>
                      <StatusBadge status={iv.status} />
                    </div>
                    <Button
                      type="button"
                      onClick={() => {
                        setSelectedId(iv.id);
                        setNavTab("dossier");
                      }}
                      className="shrink-0 rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                    >
                      Ouvrir le dossier d&apos;évaluation
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* VIEW 2: DOSSIER D'ÉVALUATION (Figma 137:75) */}
        {navTab === "dossier" && (
          <div className="space-y-6">
            <div className="flex items-center gap-2.5 rounded-xl border border-[#e2e8f0] bg-[#eef3f7] px-4 py-3 text-xs font-medium text-[#0d2b45]">
              <Clock className="h-4 w-4 text-[#1e5a6e]" />
              Accès temporaire actif jusqu&apos;à la clôture de l&apos;offre par le recruteur
            </div>

            <div className="space-y-3">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                ÉVALUATION TECHNIQUE · GRILLE OFFICIELLE
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                {selected
                  ? `${selected.candidate_name ?? "Candidat"} · ${selected.offer_title ?? "Offre"}`
                  : "Aucun entretien à évaluer"}
              </h1>

              <div className="flex flex-wrap gap-2">
                {(
                  [
                    { key: "skills", label: "Compétences qui ME sont assignées" },
                    { key: "cv", label: "CV & pièces" },
                    { key: "requirements", label: `Exigences fiche (${dossier?.version || "—"})` },
                  ] as const
                ).map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => setDossierTab(t.key)}
                    className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors ${
                      dossierTab === t.key
                        ? "bg-[#1e5a6e] text-white"
                        : "border border-[#e2e8f0] bg-white text-[#5b6b7a] hover:bg-[#eef3f7]"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            {dossierQuery.isLoading && <LoadingState label="Chargement du dossier..." />}
            {dossierQuery.isError && (
              <ErrorState
                message={dossierQuery.error.message}
                onRetry={() => dossierQuery.refetch()}
              />
            )}

            {dossier && (
              <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardContent className="p-4 text-xs leading-relaxed whitespace-pre-line text-[#0d2b45]">
                  {dossierTab === "skills" &&
                    (dossier.evaluation?.assigned_skills.join(" · ") || "Aucune compétence assignée.")}
                  {dossierTab === "cv" && (dossier.cvText || "Texte du CV indisponible.")}
                  {dossierTab === "requirements" && (dossier.qualifications || "Non renseignées.")}
                </CardContent>
              </Card>
            )}

            <div className="grid gap-6 lg:grid-cols-12">
              <Card className="rounded-2xl border-[#e2e8f0] bg-white lg:col-span-8">
                <CardHeader>
                  <CardTitle className="text-lg text-[#0d2b45]">
                    Grille d&apos;évaluation standardisée (échelle / 20)
                  </CardTitle>
                </CardHeader>
                {selected && dossier && (
                  <EvaluationForm
                    key={selected.id}
                    interview={selected}
                    dossier={dossier}
                    onSaved={setBanner}
                  />
                )}
              </Card>

              <div className="lg:col-span-4">
                <Card className="rounded-2xl border-[#e2e8f0] bg-[#eef3f7]/80">
                  <CardHeader className="pb-3">
                    <div className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-[11px] font-medium text-[#0d2b45]">
                      <Sparkles className="h-3.5 w-3.5 text-[#1e5a6e]" />
                      Assistance IA — ne remplace pas la décision humaine
                    </div>
                    <CardTitle className="pt-2 text-base text-[#0d2b45]">
                      Questions suggérées IA
                    </CardTitle>
                    <CardDescription className="text-xs">
                      Ciblées sur vos compétences assignées.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {suggestedQuestions.length === 0 && (
                      <p className="text-xs text-[#5b6b7a]">
                        Aucune question. Demandez à l&apos;assistant : « Prépare mes questions pour{" "}
                        {selected?.candidate_name ?? "ce candidat"} ».
                      </p>
                    )}
                    {suggestedQuestions.map((q, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-[#e2e8f0] bg-white p-3.5 text-xs text-[#0d2b45]"
                      >
                        <p className="font-medium">« {q.question} »</p>
                        <p className="mt-1 text-[11px] text-[#5b6b7a]">
                          À observer : {q.rationale}
                        </p>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </div>
            </div>
          </div>
        )}
      </div>

      <ConfirmModal
        open={unavailOpen}
        onOpenChange={setUnavailOpen}
        title="Signaler mon indisponibilité"
        description="Les entretiens concernés passeront en « Annulé (évaluateur) » et l'évaluateur interne sera notifié pour reprogrammer."
        confirmLabel="Confirmer mon indisponibilité"
        variant="destructive"
        requireReason
        reasonPlaceholder="Ex. Empêchement client mardi matin..."
        onConfirm={async (reason) => {
          const [start, end] = [new Date(period.start), new Date(period.end)];
          if (!(start < end)) {
            setUnavailError("Indiquez un début et une fin valides.");
            return;
          }
          try {
            await markMyUnavailability({
              evaluator_id: user!.id,
              start_at: start.toISOString(),
              end_at: end.toISOString(),
              reason,
            });
          } catch (err) {
            setUnavailError(err instanceof Error ? err.message : "Enregistrement impossible.");
            return;
          }
          setUnavailError(null);
          queryClient.invalidateQueries({ queryKey: ["op-eval-interviews"] });
          setUnavailOpen(false);
          setBanner(
            "Indisponibilité enregistrée — l'évaluateur interne et les candidats concernés sont notifiés.",
          );
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          {(["start", "end"] as const).map((edge) => (
            <div key={edge} className="space-y-1.5">
              <Label htmlFor={`unavail-${edge}`}>{edge === "start" ? "Début" : "Fin"}</Label>
              <Input
                id={`unavail-${edge}`}
                type="datetime-local"
                value={period[edge]}
                onChange={(e) => setPeriod((prev) => ({ ...prev, [edge]: e.target.value }))}
              />
            </div>
          ))}
        </div>
        {unavailError && (
          <p role="alert" className="text-sm text-red-700">
            {unavailError}
          </p>
        )}
      </ConfirmModal>
    </AppShell>
  );
}
