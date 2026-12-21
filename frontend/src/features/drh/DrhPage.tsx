import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Bot, CheckCircle2, Clock, ShieldAlert } from "lucide-react";
import { listAuditLogs, purgeExpiredApplications } from "@/api/audit";
import { getRanking, voteFinalDecision } from "@/api/decisions";
import { listRequests, reviewRequest, type ReviewDecision } from "@/api/requests";
import type { AuditLog, RecruitmentRequest } from "@/api/types";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { DataTable, type Column } from "@/components/DataTable";
import { ScoreCard } from "@/components/ScoreCard";
import { StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface MockStrategyItem {
  offerId: string;
  title: string;
  recruiter: string;
  channels: string[];
  notes: string;
  status: "PROPOSED" | "APPROVED" | "REJECTED";
  drhComment?: string;
}

const INITIAL_STRATEGIES: MockStrategyItem[] = [
  {
    offerId: "off-1",
    title: "Analyste Données Bancaires (v1.0)",
    recruiter: "Inès (Recruteur)",
    channels: ["Mobilité interne", "Plateformes emploi", "Réseau professionnel"],
    notes: "Ciblage profils BI avec expérience secteur bancaire réel.",
    status: "PROPOSED",
  },
];

export function DrhPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"requests" | "strategies" | "decisions" | "audit">("requests");
  const [reviewModal, setReviewModal] = useState<{
    req: RecruitmentRequest;
    decision: ReviewDecision;
  } | null>(null);
  const [strategies, setStrategies] = useState<MockStrategyItem[]>(INITIAL_STRATEGIES);
  const [strategyRejectTarget, setStrategyRejectTarget] = useState<MockStrategyItem | null>(null);
  const [aiDivergenceOpen, setAiDivergenceOpen] = useState<Record<string, boolean>>({});
  const [voteModal, setVoteModal] = useState<{
    applicationId: string;
    candidateName: string;
    vote: "APPROVE" | "REJECT" | "REQUEST_COMPLEMENT";
  } | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const requestsQuery = useQuery({
    queryKey: ["drh-requests"],
    queryFn: () => listRequests(),
  });

  const rankingQuery = useQuery({
    queryKey: ["drh-ranking"],
    queryFn: () => getRanking("off-1"),
  });

  const auditQuery = useQuery({
    queryKey: ["drh-audit"],
    queryFn: () => listAuditLogs(),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ id, decision, comment }: { id: string; decision: ReviewDecision; comment: string }) =>
      reviewRequest(id, decision, comment),
    onSuccess: (_, vars) => {
      queryClient.invalidateQueries({ queryKey: ["drh-requests"] });
      setReviewModal(null);
      setBanner(
        vars.decision === "APPROVED"
          ? "Demande approuvée et grille d'évaluation figée (v1.0)."
          : vars.decision === "NEEDS_CLARIFICATION"
            ? "Demande renvoyée au Manager pour précisions (≠ refusée)."
            : "Demande refusée et journalisée.",
      );
    },
  });

  const voteMutation = useMutation({
    mutationFn: ({
      applicationId,
      vote,
      comment,
    }: {
      applicationId: string;
      vote: "APPROVE" | "REJECT" | "REQUEST_COMPLEMENT";
      comment: string;
    }) => voteFinalDecision(applicationId, vote, comment),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["drh-ranking"] });
      setVoteModal(null);
      setBanner("Vote DRH enregistré.");
    },
  });

  const purgeMutation = useMutation({
    mutationFn: purgeExpiredApplications,
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["drh-audit"] });
      setBanner(`Purge rétention 1 an exécutée (${res.purged_count} dossier(s) anonymisé(s)).`);
    },
  });

  const requests = requestsQuery.data?.items ?? [];
  const pendingRequests = requests.filter((r) => r.status === "SUBMITTED" || r.status === "NEEDS_CLARIFICATION");
  const ranking = rankingQuery.data?.candidates ?? [];
  const auditLogs = auditQuery.data?.items ?? [];

  const auditColumns: Column<AuditLog>[] = [
    {
      key: "created_at",
      header: "Date",
      sortable: true,
      sortValue: (l) => l.created_at,
      render: (l) => <span className="text-xs text-slate-600">{new Date(l.created_at).toLocaleString("fr-FR")}</span>,
    },
    {
      key: "actor",
      header: "Acteur",
      render: (l) => (
        <Badge variant="outline" className="text-xs">
          {l.actor_role}
        </Badge>
      ),
    },
    {
      key: "action",
      header: "Action",
      sortable: true,
      sortValue: (l) => l.action,
      render: (l) => (
        <div>
          <p className="font-medium text-slate-900">{l.action}</p>
          {l.reason && <p className="text-xs text-slate-500">{l.reason}</p>}
        </div>
      ),
    },
    {
      key: "version",
      header: "Version fiche",
      render: (l) =>
        l.offer_version ? (
          <Badge variant="secondary">{l.offer_version}</Badge>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
    {
      key: "retention",
      header: "Rétention (1 an max)",
      render: (l) => {
        const exp = l.metadata?.retention_expires_at as string | undefined;
        const purged = Boolean(l.metadata?.is_purged);
        if (purged) {
          return (
            <Badge variant="outline" className="border-amber-300 bg-amber-50 text-amber-900">
              Purgée / Anonymisée
            </Badge>
          );
        }
        return exp ? (
          <span className="inline-flex items-center gap-1 text-xs text-slate-600">
            <Clock className="h-3 w-3" />
            Expire le {new Date(exp).toLocaleDateString("fr-FR")}
          </span>
        ) : (
          <span className="text-xs text-slate-400">Active</span>
        );
      },
    },
  ];

  return (
    <AppShell title="Espace DRH">
      <div className="space-y-6">
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            size="sm"
            variant={tab === "requests" ? "default" : "outline"}
            onClick={() => setTab("requests")}
          >
            Demandes à examiner ({pendingRequests.length})
          </Button>
          <Button
            type="button"
            size="sm"
            variant={tab === "strategies" ? "default" : "outline"}
            onClick={() => setTab("strategies")}
          >
            Stratégies ({strategies.filter((s) => s.status === "PROPOSED").length})
          </Button>
          <Button
            type="button"
            size="sm"
            variant={tab === "decisions" ? "default" : "outline"}
            onClick={() => setTab("decisions")}
          >
            Décisions finales ({ranking.length})
          </Button>
          <Button
            type="button"
            size="sm"
            variant={tab === "audit" ? "default" : "outline"}
            onClick={() => setTab("audit")}
          >
            Journal d&apos;audit & Rétention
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

        {tab === "requests" && (
          <div className="space-y-4">
            {requests.map((req) => (
              <Card key={req.id}>
                <CardHeader>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{req.title}</CardTitle>
                      <CardDescription>
                        {req.department} · {req.locations.join(", ")} · {req.headcount} poste(s)
                      </CardDescription>
                    </div>
                    <StatusBadge status={req.status} />
                  </div>
                </CardHeader>
                <CardContent className="space-y-4 text-sm">
                  <p className="text-slate-700">{req.missions}</p>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-lg bg-slate-50 p-3">
                      <p className="text-xs font-semibold text-slate-600">Compétences indispensables</p>
                      <p className="mt-1 text-xs text-slate-800">{req.must_have_skills.join(", ")}</p>
                    </div>
                    <div className="rounded-lg bg-slate-50 p-3">
                      <p className="text-xs font-semibold text-slate-600">Compétences acquérables</p>
                      <p className="mt-1 text-xs text-slate-800">
                        {req.learnable_skills.length > 0 ? req.learnable_skills.join(", ") : "Aucune"}
                      </p>
                    </div>
                  </div>

                  <div className="rounded-lg border p-3">
                    <p className="mb-2 text-xs font-semibold text-slate-700">
                      Grille d&apos;évaluation proposée par le Manager (figée à l&apos;approbation)
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {req.proposed_criteria.map((c) => (
                        <Badge key={c.label} variant="outline" className="text-xs">
                          {c.label} ({c.weight}% · /{c.max_score})
                        </Badge>
                      ))}
                    </div>
                  </div>

                  {req.status !== "APPROVED" && req.status !== "REFUSED" && (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => setReviewModal({ req, decision: "APPROVED" })}
                      >
                        Approuver & figer la grille v1.0
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100"
                        onClick={() => setReviewModal({ req, decision: "NEEDS_CLARIFICATION" })}
                      >
                        Demander des précisions (≠ refus)
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="destructive"
                        onClick={() => setReviewModal({ req, decision: "REFUSED" })}
                      >
                        Refuser la demande
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {tab === "strategies" && (
          <div className="space-y-4">
            {strategies.map((st) => (
              <Card key={st.offerId}>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{st.title}</CardTitle>
                      <CardDescription>Proposée par {st.recruiter}</CardDescription>
                    </div>
                    <Badge variant="outline">{st.status}</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="flex flex-wrap gap-2">
                    {st.channels.map((ch) => (
                      <Badge key={ch} variant="secondary">
                        {ch}
                      </Badge>
                    ))}
                  </div>
                  <p className="text-xs text-slate-600">{st.notes}</p>
                  <p className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-500">
                    Enregistrement interne uniquement — aucune diffusion externe automatisée.
                  </p>
                  {st.status === "PROPOSED" && (
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => {
                          setStrategies((prev) =>
                            prev.map((x) => (x.offerId === st.offerId ? { ...x, status: "APPROVED" } : x)),
                          );
                          setBanner("Stratégie validée — l'offre passe au statut Ouverte.");
                        }}
                      >
                        Valider la stratégie
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => setStrategyRejectTarget(st)}
                      >
                        Demander un ajustement
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {tab === "decisions" && (
          <div className="space-y-4">
            {ranking.map((cand) => (
              <Card key={cand.application_id}>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{cand.candidate_name}</CardTitle>
                      <CardDescription>Offre : Analyste Données Bancaires (v1.0)</CardDescription>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={cand.status} />
                      <span className="text-xs text-slate-500">Manager :</span>
                      <StatusBadge status={cand.manager_vote} />
                      <span className="text-xs text-slate-500">DRH :</span>
                      <StatusBadge status={cand.drh_vote} />
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <ScoreCard
                    officialScore={cand.official_score}
                    scoreSpread={cand.score_spread}
                    hasDivergence={cand.has_divergence}
                    divergenceReasons={cand.divergence_reasons}
                  />

                  {cand.has_divergence && (
                    <div className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="flex items-center gap-2 text-xs font-semibold text-indigo-950">
                          <Bot className="h-4 w-4 text-indigo-700" />
                          Assistance IA — Synthèse des divergences (ne remplace pas la décision humaine)
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            setAiDivergenceOpen((prev) => ({
                              ...prev,
                              [cand.application_id]: !prev[cand.application_id],
                            }))
                          }
                        >
                          {aiDivergenceOpen[cand.application_id] ? "Masquer" : "Analyser les avis"}
                        </Button>
                      </div>
                      {aiDivergenceOpen[cand.application_id] && (
                        <div className="mt-3 space-y-1.5 text-xs text-indigo-950">
                          <p>
                            <strong>Consensus :</strong> Solide maîtrise SQL & raisonnement analytique.
                          </p>
                          <p>
                            <strong>Divergence :</strong> L&apos;évaluateur technique (Mehdi) note 18/20 sur
                            l&apos;architecture ; le Manager émet des réserves sur l&apos;expérience bancaire directe.
                          </p>
                          <p>
                            <strong>Points à vérifier avant de trancher :</strong> Valider la durée réelle des
                            missions bancaires ou demander un complément d&apos;entretien métier.
                          </p>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      size="sm"
                      onClick={() =>
                        setVoteModal({
                          applicationId: cand.application_id,
                          candidateName: cand.candidate_name,
                          vote: "APPROVE",
                        })
                      }
                    >
                      Retenir ce candidat
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="destructive"
                      onClick={() =>
                        setVoteModal({
                          applicationId: cand.application_id,
                          candidateName: cand.candidate_name,
                          vote: "REJECT",
                        })
                      }
                    >
                      Ne pas retenir
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        setVoteModal({
                          applicationId: cand.application_id,
                          candidateName: cand.candidate_name,
                          vote: "REQUEST_COMPLEMENT",
                        })
                      }
                    >
                      <AlertTriangle className="mr-1.5 h-3.5 w-3.5 text-amber-600" />
                      Demander évaluation complémentaire
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {tab === "audit" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex items-center gap-2 text-xs text-slate-700">
                <ShieldAlert className="h-4 w-4 text-slate-600" />
                <span>
                  <strong>Politique de conservation :</strong> candidatures évaluées conservées{" "}
                  <strong>1 an maximum</strong> (couvre l&apos;audit à 6 mois).
                </span>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => purgeMutation.mutate()}
                disabled={purgeMutation.isPending}
              >
                Exécuter purge &gt; 1 an
              </Button>
            </div>

            <DataTable
              data={auditLogs}
              columns={auditColumns}
              rowKey={(l) => l.id}
              searchPlaceholder="Filtrer par action, acteur ou version..."
              searchValue={(l) => `${l.action} ${l.actor_role} ${l.offer_version ?? ""} ${l.reason ?? ""}`}
              isLoading={auditQuery.isLoading}
            />
          </div>
        )}
      </div>

      {/* Request review modal */}
      <ConfirmModal
        open={Boolean(reviewModal)}
        onOpenChange={(open) => !open && setReviewModal(null)}
        title={
          reviewModal?.decision === "APPROVED"
            ? "Approuver & figer la grille v1.0"
            : reviewModal?.decision === "NEEDS_CLARIFICATION"
              ? "Demander des précisions au Manager"
              : "Refuser la demande"
        }
        description={
          reviewModal?.decision === "NEEDS_CLARIFICATION"
            ? "La demande reste active et retourne au Manager pour précision (elle n'est pas refusée)."
            : `Confirmez votre décision pour « ${reviewModal?.req.title ?? ""} ».`
        }
        variant={reviewModal?.decision === "REFUSED" ? "destructive" : "default"}
        requireReason={reviewModal?.decision !== "APPROVED"}
        isLoading={reviewMutation.isPending}
        onConfirm={(reason) => {
          if (!reviewModal) return;
          reviewMutation.mutate({
            id: reviewModal.req.id,
            decision: reviewModal.decision,
            comment: reason,
          });
        }}
      />

      {/* Strategy adjustment modal */}
      <ConfirmModal
        open={Boolean(strategyRejectTarget)}
        onOpenChange={(open) => !open && setStrategyRejectTarget(null)}
        title="Demander un ajustement de stratégie"
        description={`Précisez l'ajustement attendu pour ${strategyRejectTarget?.title ?? ""}.`}
        requireReason
        onConfirm={(reason) => {
          if (!strategyRejectTarget) return;
          setStrategies((prev) =>
            prev.map((x) =>
              x.offerId === strategyRejectTarget.offerId
                ? { ...x, status: "REJECTED", drhComment: reason }
                : x,
            ),
          );
          setStrategyRejectTarget(null);
          setBanner("Demande d'ajustement envoyée au recruteur.");
        }}
      />

      {/* Final decision vote modal */}
      <ConfirmModal
        open={Boolean(voteModal)}
        onOpenChange={(open) => !open && setVoteModal(null)}
        title={`Décision finale — ${voteModal?.candidateName ?? ""}`}
        description={
          voteModal?.vote === "REQUEST_COMPLEMENT"
            ? "Le dossier retourne à l'étape 7 (Évaluation) et l'évaluateur interne est notifié."
            : "Confirmez votre vote DRH (la clôture définitive requiert l'alignement Manager + DRH)."
        }
        variant={voteModal?.vote === "REJECT" ? "destructive" : "default"}
        requireReason={voteModal?.vote !== "APPROVE"}
        isLoading={voteMutation.isPending}
        onConfirm={(reason) => {
          if (!voteModal) return;
          voteMutation.mutate({
            applicationId: voteModal.applicationId,
            vote: voteModal.vote,
            comment: reason || "Validé par la DRH",
          });
        }}
      />
    </AppShell>
  );
}
