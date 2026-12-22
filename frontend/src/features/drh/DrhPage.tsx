import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Clock,
  FileSearch,
  Lock,
  ShieldAlert,
} from "lucide-react";
import { summarizeDivergence } from "@/api/ai";
import { listAuditLogs, purgeExpiredApplications } from "@/api/audit";
import { getRanking, voteFinalDecision } from "@/api/decisions";
import { listOffers } from "@/api/offers";
import { listRequests, reviewRequest, type ReviewDecision } from "@/api/requests";
import type { AuditLog, RecruitmentRequest } from "@/api/types";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { DataTable, type Column } from "@/components/DataTable";
import { MockAiNotice } from "@/components/MockAiNotice";
import { StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface MockStrategyItem {
  offerId: string;
  title: string;
  recruiter: string;
  locations: string;
  channels: Array<{ key: string; label: string; selected: boolean }>;
  notes: string;
  status: "PROPOSED" | "APPROVED" | "REJECTED";
  drhComment?: string;
}

const INITIAL_STRATEGIES: MockStrategyItem[] = [
  {
    offerId: "off-1",
    title: "Ingénieur Cloud & Sécurité",
    recruiter: "Salima Kaci (Recruteur interne)",
    locations: "Oran / Tlemcen",
    channels: [
      { key: "INTERNAL", label: "Interne", selected: true },
      { key: "JOBBOARD", label: "Plateformes", selected: true },
      { key: "NETWORK", label: "Réseaux", selected: true },
      { key: "AGENCY", label: "Cabinet spécialisé", selected: false },
    ],
    notes:
      "Priorité à la mobilité interne puis diffusion sur les plateformes techniques et réseaux professionnels locaux (Oran et Tlemcen). Le recours à un cabinet spécialisé n'est pas nécessaire à ce stade.",
    status: "PROPOSED",
  },
];

function DivergenceAnalysis({ applicationId }: { applicationId: string }) {
  const query = useQuery({
    queryKey: ["divergence-summary", applicationId],
    queryFn: () => summarizeDivergence(applicationId),
    staleTime: Infinity,
    retry: false,
  });
  if (query.isPending) return <p>Analyse des avis en cours…</p>;
  if (query.isError) return <p role="alert">Analyse indisponible : {query.error.message}</p>;
  const sections = [
    { title: "Accords", points: query.data.consensus_points },
    { title: "Désaccords", points: query.data.divergence_points },
    { title: "À vérifier avant de décider", points: query.data.verification_points },
  ];
  return (
    <>
      <MockAiNotice />
      {sections
        .filter((s) => s.points.length > 0)
        .map((s) => (
          <div key={s.title}>
            <strong>{s.title} :</strong>
            <ul className="list-disc pl-5">
              {s.points.map((p) => (
                <li key={p.text}>{p.text}</li>
              ))}
            </ul>
          </div>
        ))}
      {query.data.summary_text && <p className="whitespace-pre-line">{query.data.summary_text}</p>}
    </>
  );
}

export function DrhPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"dashboard" | "requests" | "strategies" | "decisions" | "audit">(
    "dashboard",
  );
  const [priorityFilter, setPriorityFilter] = useState<"all" | "requests" | "strategies" | "decisions">(
    "all",
  );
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
  const [selectedOfferId, setSelectedOfferId] = useState<string>();

  const requestsQuery = useQuery({
    queryKey: ["drh-requests"],
    queryFn: () => listRequests(),
  });

  const offersQuery = useQuery({
    queryKey: ["drh-offers"],
    queryFn: () => listOffers("OPEN"),
  });
  const offers = offersQuery.data?.items ?? [];
  const rankingOfferId = selectedOfferId ?? offers[0]?.id;

  const rankingQuery = useQuery({
    queryKey: ["drh-ranking", rankingOfferId],
    queryFn: () => getRanking(rankingOfferId!),
    enabled: Boolean(rankingOfferId),
  });

  const auditQuery = useQuery({
    queryKey: ["drh-audit"],
    queryFn: () => listAuditLogs(),
  });

  const reviewMutation = useMutation({
    mutationFn: ({
      id,
      decision,
      comment,
    }: {
      id: string;
      decision: ReviewDecision;
      comment: string;
    }) => reviewRequest(id, decision, comment),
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
  const pendingRequests = requests.filter(
    (r) => r.status === "SUBMITTED" || r.status === "NEEDS_CLARIFICATION",
  );
  const pendingStrategies = strategies.filter((s) => s.status === "PROPOSED");
  const ranking = rankingQuery.data?.candidates ?? [];
  const divergenceCount = ranking.filter((c) => c.has_divergence).length;
  const auditLogs = auditQuery.data?.items ?? [];

  const priorityRows = [
    ...pendingRequests.map((r) => ({
      id: r.id,
      kind: "requests" as const,
      title: r.title,
      actionType: "Examen demande & grille",
      status: r.status,
      emitter: r.department,
      targetTab: "requests" as const,
    })),
    ...pendingStrategies.map((s) => ({
      id: s.offerId,
      kind: "strategies" as const,
      title: s.title,
      actionType: "Validation stratégie canaux",
      status: "STRATEGY_PENDING" as const,
      emitter: s.recruiter,
      targetTab: "strategies" as const,
    })),
    ...ranking.map((c) => ({
      id: c.application_id,
      kind: "decisions" as const,
      title: `${c.candidate_name} · Offre active`,
      actionType: c.has_divergence ? "Arbitrage divergence" : "Double validation finale",
      status: c.status,
      emitter: "Synthèse Recruteur",
      targetTab: "decisions" as const,
    })),
  ].filter((row) => priorityFilter === "all" || row.kind === priorityFilter);

  const auditColumns: Column<AuditLog>[] = [
    {
      key: "created_at",
      header: "Horodatage",
      sortable: true,
      sortValue: (l) => l.created_at,
      render: (l) => (
        <span className="text-xs text-[#5b6b7a]">
          {new Date(l.created_at).toLocaleString("fr-FR")}
        </span>
      ),
    },
    {
      key: "actor",
      header: "Acteur & Rôle",
      render: (l) => (
        <Badge variant="outline" className="border-[#e2e8f0] text-xs text-[#0d2b45]">
          {l.actor_role}
        </Badge>
      ),
    },
    {
      key: "action",
      header: "Action & Motif",
      sortable: true,
      sortValue: (l) => l.action,
      render: (l) => (
        <div>
          <p className="text-sm font-medium text-[#0d2b45]">{l.action}</p>
          {l.reason && <p className="text-xs text-[#5b6b7a]">Motif : {l.reason}</p>}
        </div>
      ),
    },
    {
      key: "version",
      header: "Version",
      render: (l) =>
        l.offer_version ? (
          <Badge variant="secondary" className="bg-[#eef3f7] text-[#0d2b45]">
            {l.offer_version}
          </Badge>
        ) : (
          <span className="text-xs text-[#94a3b8]">—</span>
        ),
    },
    {
      key: "retention",
      header: "Expiration / Rétention",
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
          <span className="inline-flex items-center gap-1 text-xs text-[#5b6b7a]">
            <Clock className="h-3 w-3" />
            Exp. {new Date(exp).toLocaleDateString("fr-FR")}
          </span>
        ) : (
          <span className="text-xs text-[#5b6b7a]">Active (≤ 1 an)</span>
        );
      },
    },
  ];

  return (
    <AppShell
      title="Espace DRH"
      offerId={tab === "decisions" ? rankingOfferId : undefined}
      breadcrumbSection="Espace DRH"
      activeNavKey={tab}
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

        {/* TAB 1: TABLEAU DE BORD (Figma 135:6105) */}
        {tab === "dashboard" && (
          <div className="space-y-6">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                DIRECTION RH · VUE D&apos;ENSEMBLE
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                File de traitement DRH
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Pilotez les demandes à examiner, les stratégies de sourcing, les décisions finales
                et les alertes de divergence.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card
                onClick={() => setTab("requests")}
                className="cursor-pointer rounded-2xl border-[#e2e8f0] bg-white transition-colors hover:border-[#1e5a6e]/40"
              >
                <CardContent className="space-y-1 p-4">
                  <p className="text-xs font-medium text-[#5b6b7a]">Demandes à examiner</p>
                  <p className="text-3xl font-bold text-[#0d2b45]">{pendingRequests.length}</p>
                  <p className="text-[11px] font-medium text-[#1e5a6e]">
                    Ouvrir la file d&apos;examen
                  </p>
                </CardContent>
              </Card>

              <Card
                onClick={() => setTab("strategies")}
                className="cursor-pointer rounded-2xl border-[#e2e8f0] bg-white transition-colors hover:border-[#1e5a6e]/40"
              >
                <CardContent className="space-y-1 p-4">
                  <p className="text-xs font-medium text-[#5b6b7a]">Stratégies à valider</p>
                  <p className="text-3xl font-bold text-[#0d2b45]">{pendingStrategies.length}</p>
                  <p className="text-[11px] font-medium text-[#1e5a6e]">Valider les canaux</p>
                </CardContent>
              </Card>

              <Card
                onClick={() => setTab("decisions")}
                className="cursor-pointer rounded-2xl border-[#e2e8f0] bg-white transition-colors hover:border-[#1e5a6e]/40"
              >
                <CardContent className="space-y-1 p-4">
                  <p className="text-xs font-medium text-[#5b6b7a]">
                    Décisions finales en attente
                  </p>
                  <p className="text-3xl font-bold text-[#0d2b45]">{ranking.length}</p>
                  <p className="text-[11px] font-medium text-[#1e5a6e]">Accéder au comparateur</p>
                </CardContent>
              </Card>

              <Card
                onClick={() => setTab("decisions")}
                className="cursor-pointer rounded-2xl border-[#f4d078] bg-[#fefaf0]"
              >
                <CardContent className="space-y-1 p-4">
                  <p className="text-xs font-medium text-[#92400e]">Alertes divergence</p>
                  <p className="text-3xl font-bold text-[#0d2b45]">{divergenceCount}</p>
                  <p className="text-[11px] text-[#92400e]">Écart note / avis détecté</p>
                </CardContent>
              </Card>
            </div>

            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <CardTitle className="text-base font-semibold text-[#0d2b45]">
                  Éléments prioritaires
                </CardTitle>
                <div className="flex flex-wrap gap-1.5">
                  {(
                    [
                      { key: "all", label: "Tous" },
                      { key: "requests", label: "Demandes" },
                      { key: "strategies", label: "Stratégies" },
                      { key: "decisions", label: "Décisions" },
                    ] as const
                  ).map((f) => (
                    <button
                      key={f.key}
                      type="button"
                      onClick={() => setPriorityFilter(f.key)}
                      className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                        priorityFilter === f.key
                          ? "bg-[#1e5a6e] text-white"
                          : "border border-[#e2e8f0] bg-white text-[#5b6b7a] hover:bg-[#eef3f7]"
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#e2e8f0] text-xs font-medium text-[#5b6b7a]">
                      <tr>
                        <th className="py-2.5 pr-4">Poste / Campagne</th>
                        <th className="py-2.5 pr-4">Type d&apos;action</th>
                        <th className="py-2.5 pr-4">Statut</th>
                        <th className="py-2.5 pr-4">Émetteur</th>
                        <th className="py-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f1f5f8]">
                      {priorityRows.map((row) => (
                        <tr key={`${row.kind}-${row.id}`}>
                          <td className="py-3 pr-4 font-medium text-[#0d2b45]">{row.title}</td>
                          <td className="py-3 pr-4 text-xs text-[#5b6b7a]">{row.actionType}</td>
                          <td className="py-3 pr-4">
                            <StatusBadge status={row.status} />
                          </td>
                          <td className="py-3 pr-4 text-xs text-[#5b6b7a]">{row.emitter}</td>
                          <td className="py-3 text-right">
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => setTab(row.targetTab)}
                              className="rounded-lg border-[#e2e8f0] text-xs"
                            >
                              Ouvrir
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

        {/* TAB 2: EXAMEN DES DEMANDES (Figma 135:5549) */}
        {tab === "requests" && (
          <div className="space-y-6">
            {requests.map((req) => (
              <div key={req.id} className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                      INSTRUCTION DRH · DEMANDE #{req.id.toUpperCase()}
                    </p>
                    <h1 className="mt-0.5 text-2xl font-semibold tracking-tight text-[#0d2b45]">
                      Examen de la demande · {req.title}
                    </h1>
                    <p className="text-sm text-[#5b6b7a]">
                      {req.department} · {req.locations.join(" / ")} · {req.headcount} poste(s)
                    </p>
                  </div>
                  <StatusBadge status={req.status} />
                </div>

                <div className="grid gap-5 lg:grid-cols-12">
                  <Card className="rounded-2xl border-[#e2e8f0] bg-white lg:col-span-7">
                    <CardHeader>
                      <CardTitle className="text-base text-[#0d2b45]">
                        Détail du besoin exprimé
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4 text-sm">
                      <p className="text-[#0d2b45]">{req.missions}</p>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div className="rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-3.5">
                          <p className="text-xs font-semibold text-[#0d2b45]">
                            Compétences indispensables
                          </p>
                          <ul className="mt-1.5 space-y-1 text-xs text-[#5b6b7a]">
                            {req.must_have_skills.map((s) => (
                              <li key={s}>• {s}</li>
                            ))}
                          </ul>
                        </div>
                        <div className="rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-3.5">
                          <p className="text-xs font-semibold text-[#0d2b45]">
                            Compétences acquérables
                          </p>
                          <ul className="mt-1.5 space-y-1 text-xs text-[#5b6b7a]">
                            {req.learnable_skills.length > 0 ? (
                              req.learnable_skills.map((s) => <li key={s}>• {s}</li>)
                            ) : (
                              <li>Aucune</li>
                            )}
                          </ul>
                        </div>
                      </div>
                    </CardContent>
                  </Card>

                  <div className="space-y-4 lg:col-span-5">
                    <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                      <CardHeader className="flex flex-row items-center justify-between pb-2">
                        <CardTitle className="text-base text-[#0d2b45]">
                          Grille à figer (v1.0)
                        </CardTitle>
                        <Badge
                          variant="outline"
                          className="border-emerald-300 bg-emerald-50 text-emerald-800"
                        >
                          Total : 100 %
                        </Badge>
                      </CardHeader>
                      <CardContent className="space-y-2">
                        {req.proposed_criteria.map((c) => (
                          <div
                            key={c.label}
                            className="flex items-center justify-between rounded-lg border border-[#e2e8f0] bg-[#f7f9fb] px-3 py-2 text-xs"
                          >
                            <span className="font-medium text-[#0d2b45]">{c.label}</span>
                            <span className="font-semibold text-[#1e5a6e]">{c.weight} %</span>
                          </div>
                        ))}
                      </CardContent>
                    </Card>

                    {req.status !== "APPROVED" && req.status !== "REFUSED" && (
                      <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                        <CardHeader className="pb-2">
                          <CardTitle className="text-base text-[#0d2b45]">
                            Décision d&apos;examen
                          </CardTitle>
                        </CardHeader>
                        <CardContent className="flex flex-col gap-2">
                          <Button
                            type="button"
                            onClick={() => setReviewModal({ req, decision: "APPROVED" })}
                            className="w-full rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                          >
                            Approuver & figer la grille v1.0
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            className="w-full rounded-xl border-[#f4d078] bg-[#fef7e0] text-[#78350f] hover:bg-[#fdeeb8]"
                            onClick={() => setReviewModal({ req, decision: "NEEDS_CLARIFICATION" })}
                          >
                            Demander des précisions (≠ refusée)
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            className="w-full rounded-xl border-red-200 text-red-700 hover:bg-red-50"
                            onClick={() => setReviewModal({ req, decision: "REFUSED" })}
                          >
                            Refuser la demande
                          </Button>
                        </CardContent>
                      </Card>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* TAB 3: VALIDATION STRATÉGIES (Figma 135:5408) */}
        {tab === "strategies" && (
          <div className="space-y-6">
            {strategies.map((st) => (
              <div key={st.offerId} className="space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                      SOURCING & DIFFUSION · VALIDATION
                    </p>
                    <h1 className="mt-0.5 text-2xl font-semibold tracking-tight text-[#0d2b45]">
                      Validation de stratégie · {st.title}
                    </h1>
                    <p className="text-sm text-[#5b6b7a]">
                      Proposée par {st.recruiter} · Fiche de poste v1.0 · {st.locations}.
                    </p>
                  </div>
                  <StatusBadge
                    status={
                      st.status === "PROPOSED"
                        ? "STRATEGY_PENDING"
                        : st.status === "APPROVED"
                          ? "OPEN"
                          : "DRAFT"
                    }
                  />
                </div>

                <div className="flex items-center gap-2 rounded-xl border border-[#e2e8f0] bg-[#eef3f7] px-4 py-3 text-xs font-medium text-[#0d2b45]">
                  <Lock className="h-4 w-4 text-[#1e5a6e]" />
                  Enregistrement interne uniquement — aucune diffusion externe automatisée
                </div>

                <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                  <CardHeader>
                    <CardTitle className="text-base text-[#0d2b45]">
                      Canaux de sourcing sélectionnés
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      {st.channels.map((ch) => (
                        <div
                          key={ch.key}
                          className={`flex items-center justify-between rounded-xl border p-3.5 text-sm ${
                            ch.selected
                              ? "border-[#1e5a6e] bg-[#eef3f7]/60 font-medium text-[#0d2b45]"
                              : "border-[#e2e8f0] bg-[#f7f9fb] text-[#5b6b7a]"
                          }`}
                        >
                          <span>{ch.label}</span>
                          {ch.selected ? (
                            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#1e5a6e] text-white">
                              <Check className="h-3 w-3" />
                            </span>
                          ) : (
                            <span className="text-[11px]">Non retenu</span>
                          )}
                        </div>
                      ))}
                    </div>

                    <div className="rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-4">
                      <p className="text-xs font-semibold text-[#0d2b45]">
                        Justification du recruteur
                      </p>
                      <p className="mt-1 text-sm text-[#5b6b7a]">{st.notes}</p>
                    </div>

                    {st.status === "PROPOSED" && (
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          onClick={() => {
                            setStrategies((prev) =>
                              prev.map((x) =>
                                x.offerId === st.offerId ? { ...x, status: "APPROVED" } : x,
                              ),
                            );
                            setBanner("Stratégie validée — l'offre passe au statut Ouverte.");
                          }}
                          className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                        >
                          Valider
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => setStrategyRejectTarget(st)}
                          className="rounded-xl border-[#e2e8f0]"
                        >
                          Demander ajustement
                        </Button>
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>
            ))}
          </div>
        )}

        {/* TAB 4: CENTRE DE DÉCISION (Figma 135:5908) */}
        {tab === "decisions" && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                  ARBITRAGE FINAL · COMPARATEUR
                </p>
                <h1 className="mt-0.5 text-2xl font-semibold tracking-tight text-[#0d2b45]">
                  Centre de décision
                </h1>
                <p className="text-sm text-[#5b6b7a]">
                  Comparateur des finalistes (scores officiels pondérés) et validation conjointe
                  DRH / Manager.
                </p>
              </div>
            </div>

            <label className="flex flex-wrap items-center gap-2 text-sm text-[#0d2b45]">
              Offre
              <select
                value={rankingOfferId ?? ""}
                onChange={(e) => setSelectedOfferId(e.target.value)}
                className="rounded-lg border border-[#e2e8f0] bg-white px-3 py-1.5 text-sm"
              >
                {offers.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.current_version?.title ?? "Offre sans titre"}
                  </option>
                ))}
              </select>
            </label>
            {rankingQuery.isSuccess && ranking.length === 0 && (
              <p className="text-sm text-[#5b6b7a]">Aucune candidature évaluée sur cette offre.</p>
            )}

            {ranking.map((cand) => (
              <Card key={cand.application_id} className="rounded-2xl border-[#e2e8f0] bg-white">
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="text-base text-[#0d2b45]">
                        {cand.candidate_name}
                      </CardTitle>
                      <CardDescription>Grille v1.0 figée</CardDescription>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge className="bg-[#0d2b45] text-white">
                        {cand.official_score != null
                          ? `${cand.official_score.toFixed(1)} / 20`
                          : "—"}
                      </Badge>
                      <StatusBadge status={cand.manager_vote} />
                      <StatusBadge status={cand.drh_vote} />
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {cand.has_divergence && (
                    <div className="rounded-xl border border-[#f4d078] bg-[#fef7e0] p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="flex items-center gap-2 text-xs font-semibold text-[#78350f]">
                          <AlertTriangle className="h-4 w-4 text-[#d97706]" />
                          {cand.divergence_reasons.join(" · ") ||
                            "Écart entre note technique et avis opérationnel"}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          className="border-[#f4d078] bg-white text-xs text-[#0d2b45]"
                          onClick={() =>
                            setAiDivergenceOpen((prev) => ({
                              ...prev,
                              [cand.application_id]: !prev[cand.application_id],
                            }))
                          }
                        >
                          <Bot className="mr-1.5 h-3.5 w-3.5 text-[#1e5a6e]" />
                          {aiDivergenceOpen[cand.application_id] ? "Masquer" : "Analyser les avis"}
                        </Button>
                      </div>
                      {aiDivergenceOpen[cand.application_id] && (
                        <div className="mt-3 space-y-1 rounded-lg bg-white/90 p-3 text-xs text-[#0d2b45]">
                          <p className="text-[11px] font-medium text-[#1e5a6e]">
                            Assistance IA — ne remplace pas la décision humaine
                          </p>
                          <DivergenceAnalysis applicationId={cand.application_id} />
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
                      className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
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
                      className="rounded-xl"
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
                      className="rounded-xl border-[#e2e8f0]"
                    >
                      <FileSearch className="mr-1.5 h-3.5 w-3.5 text-amber-600" />
                      Demander évaluation complémentaire
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {/* TAB 5: JOURNAL D'AUDIT (Figma 135:5724) */}
        {tab === "audit" && (
          <div className="space-y-6">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                CONFORMITÉ & TRAÇABILITÉ · RGPD
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                Journal d&apos;audit et rétention
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Traçabilité horodatée des décisions, versions de fiches de poste et cycle de purge
                des candidatures.
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#e2e8f0] bg-white p-4">
              <div className="flex items-center gap-2.5 text-xs text-[#0d2b45]">
                <ShieldAlert className="h-4 w-4 text-[#1e5a6e]" />
                <span>
                  Conservation des candidatures évaluées : <strong>1 an max</strong>
                </span>
                <Badge variant="outline" className="border-[#e2e8f0] bg-[#eef3f7] text-[#0d2b45]">
                  Rétention ≤ 1 an
                </Badge>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => purgeMutation.mutate()}
                disabled={purgeMutation.isPending}
                className="rounded-xl border-[#e2e8f0]"
              >
                Exécuter purge &gt; 1 an
              </Button>
            </div>

            <DataTable
              data={auditLogs}
              columns={auditColumns}
              rowKey={(l) => l.id}
              searchPlaceholder="Filtrer par action, acteur ou version..."
              searchValue={(l) =>
                `${l.action} ${l.actor_role} ${l.offer_version ?? ""} ${l.reason ?? ""}`
              }
              isLoading={auditQuery.isLoading}
            />
          </div>
        )}
      </div>

      {/* Modals */}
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
