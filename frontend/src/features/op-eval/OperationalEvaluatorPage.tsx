import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CheckCircle2, Lock, ShieldCheck, UserX } from "lucide-react";
import type { Recommendation } from "@/api/enums";
import { listApplicationEvaluations, upsertEvaluation } from "@/api/evaluations";
import { listInterviews, markMyUnavailability } from "@/api/interviews";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { Forbidden403View } from "@/components/StateViews";
import { INTERVIEW_TYPE_LABELS, StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const FROZEN_CRITERIA = [
  { id: "c1", label: "Expérience Power BI & SQL (Technique)", weight: 50, max_score: 20 },
  { id: "c2", label: "Analyse & raisonnement", weight: 30, max_score: 20 },
  { id: "c3", label: "Restitution métier", weight: 20, max_score: 20 },
];

export function OperationalEvaluatorPage() {
  const queryClient = useQueryClient();
  const [dossierTab, setDossierTab] = useState<"cv" | "requirements" | "skills">("skills");
  const [unavailOpen, setUnavailOpen] = useState(false);
  const [simulateClosed, setSimulateClosed] = useState(false);
  const [scores, setScores] = useState<Record<string, number>>({ c1: 16, c2: 15, c3: 17 });
  const [overallComment, setOverallComment] = useState("");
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

  if (simulateClosed) {
    return (
      <AppShell title="Espace Évaluateur opérationnel">
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button type="button" size="sm" variant="outline" onClick={() => setSimulateClosed(false)}>
              Revenir à une offre ouverte
            </Button>
          </div>
          <Forbidden403View
            title="Accès révoqué — Offre clôturée par le recruteur"
            description="Le recruteur a clôturé cette campagne de recrutement. L'accès aux CV et dossiers candidats est immédiatement désactivé."
            backTo="/evaluator"
          />
        </div>
      </AppShell>
    );
  }

  const interviews = interviewsQuery.data ?? [];
  const suggestedQuestions = evalsQuery.data?.[0]?.ai_suggested_questions ?? [];

  return (
    <AppShell title="Espace Évaluateur opérationnel">
      <div className="space-y-6">
        {/* Security banner + quick actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50/70 px-4 py-3 text-xs text-blue-950">
          <span className="flex items-center gap-2 font-medium">
            <ShieldCheck className="h-4 w-4 text-blue-700" />
            Accès temporaire actif jusqu&apos;à la clôture de l&apos;offre par le recruteur.
          </span>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="outline" onClick={() => setUnavailOpen(true)}>
              <UserX className="mr-1.5 h-3.5 w-3.5 text-amber-600" />
              Signaler mon indisponibilité
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setSimulateClosed(true)}>
              <Lock className="mr-1.5 h-3.5 w-3.5" />
              Tester état offre clôturée (403)
            </Button>
          </div>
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

        {/* My interviews */}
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
              <CardContent className="space-y-1.5 text-xs text-slate-600">
                <p>
                  <strong>Date :</strong>{" "}
                  {iv.start_at ? new Date(iv.start_at).toLocaleString("fr-FR") : "À confirmer"}
                </p>
                <p>
                  <strong>Lieu / Lien :</strong> {iv.location_or_link}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>

        {/* Evaluation dossier + AI Questions */}
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-8">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Dossier — Sarah Boudiaf (Offre v1.0)</CardTitle>
                <div className="flex flex-wrap gap-2 pt-2">
                  <Button
                    type="button"
                    size="sm"
                    variant={dossierTab === "skills" ? "default" : "outline"}
                    onClick={() => setDossierTab("skills")}
                  >
                    Mes compétences à évaluer
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={dossierTab === "cv" ? "default" : "outline"}
                    onClick={() => setDossierTab("cv")}
                  >
                    CV & pièces
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={dossierTab === "requirements" ? "default" : "outline"}
                    onClick={() => setDossierTab("requirements")}
                  >
                    Exigences fiche (v1.0)
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="text-sm">
                {dossierTab === "skills" && (
                  <div className="space-y-2 rounded-lg border border-indigo-200 bg-indigo-50/50 p-3">
                    <p className="text-xs font-semibold text-indigo-950">
                      Compétences qui VOUS sont assignées :
                    </p>
                    <div className="flex gap-2">
                      <Badge>Power BI</Badge>
                      <Badge>SQL</Badge>
                    </div>
                  </div>
                )}
                {dossierTab === "cv" && (
                  <p className="rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
                    2023–2025 : Analyste BI — Banque Extérieure. Création de 12 tableaux de bord Power BI
                    de suivi du risque crédit et requêtage SQL avancé.
                  </p>
                )}
                {dossierTab === "requirements" && (
                  <p className="text-xs text-slate-700">
                    Indispensables : Power BI, SQL, Secteur bancaire. Acquérables : Python.
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Grille d&apos;évaluation figée (v1.0)</CardTitle>
                <CardDescription>
                  Échelle uniforme sur 20 — distingue critères techniques et raisonnement.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {FROZEN_CRITERIA.map((c) => (
                  <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3">
                    <div>
                      <p className="text-sm font-medium">{c.label}</p>
                      <p className="text-xs text-slate-500">Pondération : {c.weight} %</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Input
                        type="number"
                        min={0}
                        max={c.max_score}
                        className="w-20"
                        value={scores[c.id] ?? 0}
                        onChange={(e) =>
                          setScores((prev) => ({ ...prev, [c.id]: Number(e.target.value) }))
                        }
                      />
                      <span className="text-xs text-slate-500">/ {c.max_score}</span>
                    </div>
                  </div>
                ))}

                <div className="space-y-1.5">
                  <Label>Recommandation globale</Label>
                  <select
                    value={recommendation}
                    onChange={(e) => setRecommendation(e.target.value as Recommendation)}
                    className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  >
                    <option value="STRONG_YES">Très favorable (STRONG_YES)</option>
                    <option value="YES">Favorable (YES)</option>
                    <option value="MAYBE">Mitigé (MAYBE)</option>
                    <option value="NO">Défavorable (NO)</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label>Observations libres</Label>
                  <Textarea
                    rows={3}
                    value={overallComment}
                    onChange={(e) => setOverallComment(e.target.value)}
                    placeholder="Points forts, points à vérifier..."
                  />
                </div>

                <Button
                  type="button"
                  onClick={() => submitEvalMutation.mutate()}
                  disabled={submitEvalMutation.isPending}
                >
                  Soumettre l&apos;évaluation
                </Button>
              </CardContent>
            </Card>
          </div>

          {/* Suggested questions side panel */}
          <div className="lg:col-span-4">
            <Card className="border-indigo-200 bg-indigo-50/40">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm text-indigo-950">
                  <Bot className="h-4 w-4 text-indigo-700" />
                  Questions suggérées par l&apos;IA
                </CardTitle>
                <CardDescription className="text-xs">
                  Ciblées sur vos compétences assignées.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {suggestedQuestions.map((q, idx) => (
                  <div key={idx} className="rounded-lg border border-indigo-100 bg-white p-3 text-xs">
                    {q.skill && (
                      <Badge variant="secondary" className="mb-1 text-[10px]">
                        {q.skill}
                      </Badge>
                    )}
                    <p className="font-medium text-slate-900">{q.question}</p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      À observer : {q.what_to_observe}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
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
          setBanner("Indisponibilité enregistrée — l'évaluateur interne et les candidats ont été notifiés.");
        }}
      />
    </AppShell>
  );
}
