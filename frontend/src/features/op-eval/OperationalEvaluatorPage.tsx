import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Calendar, CheckCircle2, Clock, Lock, Sparkles, UserX } from "lucide-react";
import type { Recommendation } from "@/api/enums";
import { listApplicationEvaluations, upsertEvaluation } from "@/api/evaluations";
import { listInterviews, markMyUnavailability } from "@/api/interviews";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { INTERVIEW_TYPE_LABELS } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const FROZEN_CRITERIA = [
  { id: "c1", label: "1. Technique · Power BI & SQL en production (50 %)", weight: 50, max_score: 20 },
  { id: "c2", label: "2. Raisonnement · Analyse & diagnostic (30 %)", weight: 30, max_score: 20 },
];

export function OperationalEvaluatorPage() {
  const queryClient = useQueryClient();
  const [navTab, setNavTab] = useState<"agenda" | "dossier">("agenda");
  const [dossierTab, setDossierTab] = useState<"skills" | "cv" | "requirements">("skills");
  const [unavailOpen, setUnavailOpen] = useState(false);
  const [simulateClosed, setSimulateClosed] = useState(false);
  const [scores, setScores] = useState<Record<string, number>>({ c1: 17, c2: 16 });
  const [overallComment, setOverallComment] = useState(
    "Très bonne maîtrise technique et raisonnement structuré.",
  );
  const [recommendation, setRecommendation] = useState<Recommendation>("YES");
  const [banner, setBanner] = useState<string | null>(null);

  const interviewsQuery = useQuery({
    queryKey: ["op-eval-interviews"],
    queryFn: () => listInterviews(),
  });

  const evalsQuery = useQuery({
    queryKey: ["op-eval-questions", "app-1"],
    queryFn: () => listApplicationEvaluations("app-1"),
  });

  const submitEvalMutation = useMutation({
    mutationFn: () =>
      upsertEvaluation("int-1", {
        overall_comment: overallComment,
        recommendation,
        scores: FROZEN_CRITERIA.map((c) => ({
          criterion_id: c.id,
          score: scores[c.id] ?? 0,
        })),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["op-eval-questions", "app-1"] });
      setBanner("Grille d'évaluation soumise avec succès.");
    },
  });

  const interviews = interviewsQuery.data ?? [];
  const suggestedQuestions = evalsQuery.data?.[0]?.ai_suggested_questions ?? [];

  if (simulateClosed) {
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
                        {iv.candidate_name ?? "Candidat"} — Analyste Données Bancaires
                      </p>
                      <p className="text-xs text-[#5b6b7a]">
                        Compétences assignées :{" "}
                        {iv.evaluators.flatMap((e) => e.assigned_skills).join(" · ") ||
                          "Power BI · SQL"}
                      </p>
                    </div>
                    <Button
                      type="button"
                      onClick={() => setNavTab("dossier")}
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
                Sarah Boudiaf · Analyste Données Bancaires
              </h1>

              <div className="flex flex-wrap gap-2">
                {(
                  [
                    { key: "skills", label: "Compétences qui ME sont assignées" },
                    { key: "cv", label: "CV & pièces" },
                    { key: "requirements", label: "Exigences fiche (v1.0)" },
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

            {dossierTab === "cv" && (
              <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardContent className="p-4 text-xs leading-relaxed text-[#0d2b45]">
                  2023–2025 : Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power
                  BI de suivi du risque crédit et requêtage SQL avancé.
                </CardContent>
              </Card>
            )}

            {dossierTab === "requirements" && (
              <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardContent className="p-4 text-xs text-[#0d2b45]">
                  Indispensables : Power BI, SQL, Secteur bancaire. Acquérables : Python.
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
                <CardContent className="space-y-4">
                  {FROZEN_CRITERIA.map((c) => (
                    <div
                      key={c.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e2e8f0] p-4"
                    >
                      <span className="text-sm font-medium text-[#0d2b45]">{c.label}</span>
                      <div className="flex items-center gap-2">
                        <Input
                          type="number"
                          min={0}
                          max={c.max_score}
                          value={scores[c.id] ?? 0}
                          onChange={(e) =>
                            setScores((prev) => ({ ...prev, [c.id]: Number(e.target.value) }))
                          }
                          className="h-8 w-16 rounded-lg bg-[#f7f9fb] text-center text-xs font-semibold"
                        />
                        <Badge className="rounded-lg bg-[#0d2b45] px-2.5 py-1 text-xs text-white">
                          Note : {scores[c.id] ?? 0} / {c.max_score}
                        </Badge>
                      </div>
                    </div>
                  ))}

                  <div className="space-y-1.5">
                    <Label className="text-xs font-semibold text-[#0d2b45]">
                      Observations libres
                    </Label>
                    <Textarea
                      rows={3}
                      value={overallComment}
                      onChange={(e) => setOverallComment(e.target.value)}
                      className="rounded-xl bg-[#f7f9fb] text-sm"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label className="text-xs font-semibold text-[#0d2b45]">
                      Appréciation globale
                    </Label>
                    <select
                      value={recommendation}
                      onChange={(e) => setRecommendation(e.target.value as Recommendation)}
                      className="flex h-10 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 text-sm"
                    >
                      <option value="STRONG_YES">Très favorable</option>
                      <option value="YES">Favorable</option>
                      <option value="MAYBE">Mitigé</option>
                      <option value="NO">Défavorable</option>
                    </select>
                  </div>

                  <div className="flex flex-wrap justify-end gap-2 pt-2">
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setBanner("Brouillon enregistré localement.")}
                      className="rounded-xl border-[#e2e8f0]"
                    >
                      Enregistrer brouillon
                    </Button>
                    <Button
                      type="button"
                      onClick={() => submitEvalMutation.mutate()}
                      disabled={submitEvalMutation.isPending}
                      className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                    >
                      Soumettre l&apos;évaluation
                    </Button>
                  </div>
                </CardContent>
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
                    {suggestedQuestions.map((q, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-[#e2e8f0] bg-white p-3.5 text-xs text-[#0d2b45]"
                      >
                        <p className="font-medium">« {q.question} »</p>
                        <p className="mt-1 text-[11px] text-[#5b6b7a]">
                          À observer : {q.what_to_observe}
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
          await markMyUnavailability(reason);
          queryClient.invalidateQueries({ queryKey: ["op-eval-interviews"] });
          setUnavailOpen(false);
          setBanner(
            "Indisponibilité enregistrée — l'évaluateur interne et les candidats ont été notifiés.",
          );
        }}
      />
    </AppShell>
  );
}
