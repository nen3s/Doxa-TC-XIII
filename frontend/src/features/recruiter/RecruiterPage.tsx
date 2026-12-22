import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Lock,
  Search,
  Send,
  Sparkles,
  UserX,
} from "lucide-react";
import { draftOffer } from "@/api/ai";
import {
  listOfferApplications,
  preselectApplication,
  reportEvaluatorUnavailability,
  transmitToDrh,
  type MockApplicationItem,
} from "@/api/applications";
import type { SearchChannel } from "@/api/enums";
import { closeOffer, createOfferVersion, listOffers, submitStrategy } from "@/api/offers";
import type { JobOffer } from "@/api/types";
import { MockAiNotice } from "@/components/MockAiNotice";
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const CHANNELS: Array<{ value: SearchChannel; label: string }> = [
  { value: "INTERNAL", label: "Interne" },
  { value: "JOBBOARD", label: "Plateformes" },
  { value: "NETWORK", label: "Réseaux" },
  { value: "AGENCY", label: "Cabinet spécialisé" },
];

const QUICK_REJECT_REASONS = [
  "Expérience insuffisante",
  "Compétence bloquante absente",
  "Hors localisation",
];

export function RecruiterPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"portfolio" | "detail" | "screening" | "synthesis">("portfolio");
  const [selectedOfferId, setSelectedOfferId] = useState<string>();
  const [selectedApp, setSelectedApp] = useState<MockApplicationItem | null>(null);
  const [docTab, setDocTab] = useState<"CV" | "COVER_LETTER" | "DIPLOMA">("CV");
  const [ragQuery, setRagQuery] = useState("Power BI banque");
  const [rejectReason, setRejectReason] = useState("");
  const [closeModalOffer, setCloseModalOffer] = useState<JobOffer | null>(null);
  const [unavailOpen, setUnavailOpen] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  const [offerDesc, setOfferDesc] = useState(
    "Concevoir des tableaux de bord Power BI et fiabiliser les indicateurs de risque bancaire.",
  );
  const [selectedChannels, setSelectedChannels] = useState<SearchChannel[]>([
    "INTERNAL",
    "JOBBOARD",
    "NETWORK",
  ]);
  const [strategyNotes, setStrategyNotes] = useState(
    "Priorité mobilité interne puis plateformes techniques locales.",
  );

  const offersQuery = useQuery({
    queryKey: ["recruiter-offers"],
    queryFn: () => listOffers(),
  });

  const offers = offersQuery.data?.items ?? [];
  const currentOffer = offers.find((o) => o.id === selectedOfferId) ?? offers[0];

  const appsQuery = useQuery({
    queryKey: ["recruiter-apps", currentOffer?.id, ragQuery],
    queryFn: () => listOfferApplications(currentOffer!.id),
    enabled: Boolean(currentOffer),
  });

  const draftMutation = useMutation({ mutationFn: draftOffer, onSuccess: setOfferDesc });

  const transmitMutation = useMutation({
    mutationFn: (ids: string[]) => Promise.all(ids.map(transmitToDrh)),
    onSuccess: () => setBanner("Dossiers évalués transmis à la DRH et au manager."),
    onError: (err) => setBanner(`Transmission incomplète : ${err.message}`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["recruiter-apps"] }),
  });

  const closeMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => closeOffer(id, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recruiter-offers"] });
      setCloseModalOffer(null);
      setBanner(
        "Offre clôturée — l'accès des évaluateurs opérationnels aux CV est immédiatement révoqué.",
      );
    },
  });

  const preselectMutation = useMutation({
    mutationFn: ({
      id,
      decision,
      reason,
      askManager,
    }: {
      id: string;
      decision: "PRESELECTED" | "REJECTED";
      reason: string;
      askManager?: boolean;
    }) => preselectApplication(id, decision, reason, askManager),
    onSuccess: (_, vars) => {
      queryClient.invalidateQueries({ queryKey: ["recruiter-apps", currentOffer?.id] });
      setRejectReason("");
      setBanner(
        vars.decision === "PRESELECTED"
          ? "Candidature présélectionnée."
          : "Candidature écartée avec motif enregistré.",
      );
    },
  });

  const apps = appsQuery.data?.items ?? [];
  const readyToTransmit = apps.filter((a) => a.status === "EVALUATED" && !a.transmitted_at);
  const activeApp = selectedApp ?? apps[0] ?? null;

  function toggleChannel(ch: SearchChannel) {
    setSelectedChannels((prev) =>
      prev.includes(ch) ? prev.filter((c) => c !== ch) : [...prev, ch],
    );
  }

  return (
    <AppShell
      title="Espace Recruteur"
      offerId={tab === "portfolio" ? undefined : currentOffer?.id}
      breadcrumbSection="Espace Recruteur"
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

        {/* TAB 1: PORTEFEUILLE D'OFFRES (Figma 135:6784) */}
        {tab === "portfolio" && (
          <div className="space-y-5">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                TALENT ACQUISITION · RECRUTEMENT ACTIF
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                Portefeuille d&apos;offres
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Pilotez l&apos;avancement de chaque campagne, le volume de CV traités et la clôture
                des accès évaluateurs.
              </p>
            </div>

            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardContent className="p-4">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#e2e8f0] text-xs font-medium text-[#5b6b7a]">
                      <tr>
                        <th className="py-3 pr-4">Offre & Version</th>
                        <th className="py-3 pr-4">Étape & Statut</th>
                        <th className="py-3 pr-4">CV reçus / présél. / éval.</th>
                        <th className="py-3 pr-4">Alertes</th>
                        <th className="py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f1f5f8]">
                      {offers.map((o) => (
                        <tr key={o.id}>
                          <td className="py-4 pr-4">
                            <div className="flex items-center gap-2">
                              <span className="font-semibold text-[#0d2b45]">
                                {o.current_version?.title ?? "Sans titre"}
                              </span>
                              <Badge variant="outline" className="border-[#e2e8f0] text-[11px]">
                                {o.current_version?.version_number ?? "v1.0"}
                              </Badge>
                            </div>
                            <p className="text-xs text-[#5b6b7a]">
                              {o.current_version?.locations.join(" / ")}
                            </p>
                          </td>
                          <td className="py-4 pr-4">
                            <StatusBadge status={o.status} />
                          </td>
                          <td className="py-4 pr-4 text-xs font-medium text-[#0d2b45]">
                            {o.id === "off-1" ? "32 / 8 / 6" : "14 / 0 / 0"}
                          </td>
                          <td className="py-4 pr-4">
                            {o.status === "OPEN" ? (
                              <Badge
                                variant="outline"
                                className="border-amber-300 bg-amber-50 text-xs text-amber-900"
                              >
                                <AlertTriangle className="mr-1 h-3 w-3" />1 désistement
                              </Badge>
                            ) : (
                              <span className="text-xs text-[#5b6b7a]">Aucune</span>
                            )}
                          </td>
                          <td className="py-4 text-right">
                            <div className="inline-flex flex-wrap justify-end gap-2">
                              <Button
                                type="button"
                                size="sm"
                                onClick={() => {
                                  setSelectedOfferId(o.id);
                                  setTab(o.status === "OPEN" ? "synthesis" : "detail");
                                }}
                                className="rounded-lg bg-[#1e5a6e] text-xs text-white hover:bg-[#164656]"
                              >
                                {o.status === "OPEN" ? "Synthèse" : "Éditer fiche"}
                              </Button>
                              {o.status === "OPEN" && (
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() => setCloseModalOffer(o)}
                                  className="rounded-lg border-red-200 text-xs text-red-700 hover:bg-red-50"
                                >
                                  Clôturer l&apos;offre
                                </Button>
                              )}
                            </div>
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

        {/* TAB 2: FICHE DE POSTE & STRATÉGIE (Figma 135:6626) */}
        {tab === "detail" && currentOffer && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                    TALENT ACQUISITION · RÉDACTION & DIFFUSION
                  </span>
                  <Badge className="bg-emerald-50 text-emerald-800 hover:bg-emerald-50">
                    v1.0 · Figée
                  </Badge>
                  <Badge variant="outline" className="border-[#e2e8f0] text-[#5b6b7a]">
                    v1.1 (brouillon)
                  </Badge>
                </div>
                <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                  Fiche de poste & Stratégie · {currentOffer.current_version?.title}
                </h1>
              </div>
              <Button
                type="button"
                disabled={draftMutation.isPending}
                onClick={() => draftMutation.mutate(currentOffer)}
                className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
              >
                <Sparkles className="mr-1.5 h-4 w-4" />
                {draftMutation.isPending ? "Rédaction en cours…" : "Générer brouillon"}
              </Button>
            </div>
            {draftMutation.isSuccess && <MockAiNotice />}
            {draftMutation.isError && (
              <p role="alert" className="text-sm text-red-700">
                Aide IA indisponible : {draftMutation.error.message}
              </p>
            )}

            <div className="grid gap-6 lg:grid-cols-12">
              <Card className="rounded-2xl border-[#e2e8f0] bg-white lg:col-span-7">
                <CardHeader className="flex flex-row items-start justify-between gap-2">
                  <CardTitle className="text-base text-[#0d2b45]">
                    Brouillon pré-rempli depuis le besoin validé
                  </CardTitle>
                  <span className="inline-flex items-center gap-1 text-[11px] text-[#5b6b7a]">
                    <Lock className="h-3 w-3" />
                    Figée dès le début des évaluations
                  </span>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-1.5">
                    <Label className="text-xs font-semibold text-[#0d2b45]">
                      Présentation du poste
                    </Label>
                    <Textarea
                      rows={4}
                      value={offerDesc}
                      onChange={(e) => setOfferDesc(e.target.value)}
                      className="rounded-xl bg-[#f7f9fb]"
                    />
                  </div>
                  <div className="space-y-1.5 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-3.5 text-xs">
                    <p className="font-semibold text-[#0d2b45]">Historique des versions</p>
                    <p className="text-[#5b6b7a]">
                      <strong>v1.0</strong> · Validée par DRH (Nadia Mansouri) le 19 déc. 2026
                    </p>
                    <p className="text-[#5b6b7a]">
                      <strong>v1.1</strong> · Ajustement rédactionnel en cours
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await createOfferVersion(currentOffer.id, {
                        title: currentOffer.current_version?.title ?? "Offre",
                        description: offerDesc,
                        locations: currentOffer.current_version?.locations ?? ["Alger"],
                        qualifications: currentOffer.current_version?.qualifications ?? "",
                        conditions: currentOffer.current_version?.conditions ?? "CDI",
                      });
                      queryClient.invalidateQueries({ queryKey: ["recruiter-offers"] });
                      setBanner("Nouvelle version v1.1 enregistrée.");
                    }}
                    className="rounded-xl border-[#e2e8f0]"
                  >
                    Enregistrer nouvelle version
                  </Button>
                </CardContent>
              </Card>

              <Card className="rounded-2xl border-[#e2e8f0] bg-white lg:col-span-5">
                <CardHeader>
                  <CardTitle className="text-base text-[#0d2b45]">Stratégie de diffusion</CardTitle>
                  <p className="text-xs text-[#5b6b7a]">
                    Enregistrement interne uniquement — aucune diffusion externe automatisée.
                  </p>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label className="text-xs font-semibold text-[#0d2b45]">
                      Canaux (sélection multiple)
                    </Label>
                    {CHANNELS.map((ch) => {
                      const active = selectedChannels.includes(ch.value);
                      return (
                        <button
                          key={ch.value}
                          type="button"
                          onClick={() => toggleChannel(ch.value)}
                          className="flex w-full items-center gap-2.5 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 py-2 text-left text-sm text-[#0d2b45]"
                        >
                          <span
                            className={`flex h-4 w-4 items-center justify-center rounded-full border ${
                              active
                                ? "border-[#1e5a6e] bg-[#1e5a6e] text-white"
                                : "border-[#94a3b8] bg-white"
                            }`}
                          >
                            {active && <Check className="h-3 w-3" />}
                          </span>
                          {ch.label}
                        </button>
                      );
                    })}
                  </div>
                  <div className="space-y-1.5">
                    <Label className="text-xs font-semibold text-[#0d2b45]">Justification</Label>
                    <Textarea
                      rows={3}
                      value={strategyNotes}
                      onChange={(e) => setStrategyNotes(e.target.value)}
                      className="rounded-xl bg-[#f7f9fb]"
                    />
                  </div>
                  <Button
                    type="button"
                    onClick={async () => {
                      await submitStrategy(currentOffer.id, selectedChannels, strategyNotes);
                      queryClient.invalidateQueries({ queryKey: ["recruiter-offers"] });
                      setBanner("Stratégie envoyée à la DRH pour validation.");
                    }}
                    className="w-full rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                  >
                    Envoyer la stratégie à la DRH
                  </Button>
                </CardContent>
              </Card>
            </div>
          </div>
        )}

        {/* TAB 3: PRÉSÉLECTION & RAG (Figma 135:6490) */}
        {tab === "screening" && (
          <div className="space-y-5">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                TALENT ACQUISITION · ANALYSE DOCUMENTAIRE
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                Présélection · {currentOffer?.current_version?.title ?? "Offre active"}
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Recherche sémantique RAG sur CV, lettres et diplômes.
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <Input
                value={ragQuery}
                onChange={(e) => setRagQuery(e.target.value)}
                placeholder="Requête sémantique (ex. Power BI banque)..."
                className="max-w-sm rounded-xl bg-white"
              />
              <Button
                type="button"
                className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
              >
                <Search className="mr-1.5 h-4 w-4" />
                Recherche sémantique
              </Button>
            </div>

            <div className="grid gap-6 lg:grid-cols-12">
              <div className="space-y-2.5 lg:col-span-5">
                <div className="flex items-center justify-between text-xs text-[#5b6b7a]">
                  <span>Tri : Pertinence RAG</span>
                  <span>1–{apps.length} sur {apps.length}</span>
                </div>
                {apps.map((app) => (
                  <Card
                    key={app.id}
                    onClick={() => setSelectedApp(app)}
                    className={`cursor-pointer rounded-2xl transition-colors ${
                      activeApp?.id === app.id
                        ? "border-[#1e5a6e] bg-[#eef3f7]/60"
                        : "border-[#e2e8f0] bg-white"
                    }`}
                  >
                    <CardContent className="flex items-start justify-between gap-2 p-4">
                      <div>
                        <p className="font-semibold text-[#0d2b45]">{app.candidate.full_name}</p>
                        <p className="mt-0.5 text-xs text-[#5b6b7a]">
                          CV, Lettre, Diplôme
                          {(app.multiOfferCount ?? 1) > 1
                            ? ` · Multi-candidatures (${app.multiOfferCount})`
                            : ""}
                        </p>
                      </div>
                      <StatusBadge status={app.status} />
                    </CardContent>
                  </Card>
                ))}
              </div>

              <div className="lg:col-span-7">
                {activeApp && (
                  <Card className="rounded-2xl border-[#e2e8f0] bg-white">
                    <CardContent className="space-y-4 p-5">
                      <div className="flex flex-wrap items-center gap-2">
                        {(
                          [
                            { key: "CV", label: `CV_${activeApp.candidate.full_name.replace(/\s+/g, "_")}.pdf` },
                            { key: "COVER_LETTER", label: "Lettre" },
                            { key: "DIPLOMA", label: "Diplôme" },
                          ] as const
                        ).map((d) => (
                          <button
                            key={d.key}
                            type="button"
                            onClick={() => setDocTab(d.key)}
                            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                              docTab === d.key
                                ? "bg-[#1e5a6e] text-white"
                                : "text-[#5b6b7a] hover:bg-[#eef3f7]"
                            }`}
                          >
                            {d.label}
                          </button>
                        ))}
                      </div>

                      <div className="inline-flex items-center gap-1.5 rounded-full bg-[#eef3f7] px-3 py-1 text-[11px] font-medium text-[#0d2b45]">
                        <Sparkles className="h-3 w-3 text-[#1e5a6e]" />
                        Assistance IA — ne remplace pas la décision humaine
                      </div>

                      <div className="space-y-2 rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] p-4 text-xs leading-relaxed text-[#0d2b45]">
                        <p className="font-mono text-[11px] text-[#5b6b7a]">
                          [CV · Expériences · p. 2]
                        </p>
                        {activeApp.ragWarning && (
                          <Badge
                            variant="outline"
                            className="border-amber-300 bg-amber-50 text-[11px] text-amber-900"
                          >
                            {activeApp.ragWarning}
                          </Badge>
                        )}
                        <p>
                          {docTab === "CV" ? (
                            <>
                              {activeApp.cvExcerpt}{" "}
                              {activeApp.ragHighlight && (
                                <mark className="rounded bg-[#cfe4ed] px-1 text-[#0d2b45]">
                                  {activeApp.ragHighlight}
                                </mark>
                              )}
                            </>
                          ) : (
                            "Pièce complémentaire disponible dans le dossier."
                          )}
                        </p>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          size="sm"
                          onClick={() =>
                            preselectMutation.mutate({
                              id: activeApp.id,
                              decision: "PRESELECTED",
                              reason: "Profil retenu pour entretien",
                            })
                          }
                          className="rounded-xl bg-[#1e5a6e] text-white hover:bg-[#164656]"
                        >
                          Présélectionner
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="destructive"
                          disabled={!rejectReason.trim()}
                          onClick={() =>
                            preselectMutation.mutate({
                              id: activeApp.id,
                              decision: "REJECTED",
                              reason: rejectReason.trim(),
                            })
                          }
                          className="rounded-xl"
                        >
                          Écarter
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            preselectMutation.mutate({
                              id: activeApp.id,
                              decision: "PRESELECTED",
                              reason: "Avis Manager sollicité",
                              askManager: true,
                            })
                          }
                          className="rounded-xl border-[#e2e8f0]"
                        >
                          Demander avis Manager
                        </Button>
                      </div>

                      <div className="space-y-2 rounded-xl border border-red-200 bg-red-50/40 p-3.5">
                        <p className="text-xs font-semibold text-red-700">
                          Motif obligatoire pour écarter :
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {QUICK_REJECT_REASONS.map((r) => (
                            <button
                              key={r}
                              type="button"
                              onClick={() => setRejectReason(r)}
                              className="rounded-full border border-[#e2e8f0] bg-white px-2.5 py-1 text-[11px] text-[#0d2b45] hover:bg-[#eef3f7]"
                            >
                              {r}
                            </button>
                          ))}
                        </div>
                        <Input
                          value={rejectReason}
                          onChange={(e) => setRejectReason(e.target.value)}
                          placeholder="Précision libre..."
                          className="bg-white text-xs"
                        />
                      </div>
                    </CardContent>
                  </Card>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 4: SYNTHÈSE DES ÉVALUATIONS (Figma 135:6314) */}
        {tab === "synthesis" && (
          <div className="space-y-5">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold tracking-widest text-[#1e5a6e] uppercase">
                TALENT ACQUISITION · TRANSMISSION
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0d2b45]">
                Synthèse des évaluations · {currentOffer?.current_version?.title}
              </h1>
              <p className="text-sm text-[#5b6b7a]">
                Consolidation des scores officiels et statuts d&apos;entretiens avant transmission à
                la DRH.
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setUnavailOpen(true)}
                className="rounded-xl border-[#e2e8f0] bg-white text-xs text-[#0d2b45]"
              >
                <UserX className="mr-1.5 h-3.5 w-3.5 text-amber-600" />
                Signaler l&apos;indisponibilité d&apos;un évaluateur
              </Button>
              <Button
                type="button"
                disabled={readyToTransmit.length === 0 || transmitMutation.isPending}
                onClick={() => transmitMutation.mutate(readyToTransmit.map((a) => a.id))}
                className="rounded-xl bg-[#1e5a6e] text-xs text-white hover:bg-[#164656]"
              >
                <Send className="mr-1.5 h-3.5 w-3.5" />
                Transmettre à la DRH ({readyToTransmit.length})
              </Button>
            </div>

            <Card className="rounded-2xl border-[#e2e8f0] bg-white">
              <CardContent className="p-4">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#e2e8f0] text-xs font-medium text-[#5b6b7a]">
                      <tr>
                        <th className="py-3 pr-4">Candidat</th>
                        <th className="py-3 pr-4">Score officiel</th>
                        <th className="py-3 pr-4">Statut candidature</th>
                        <th className="py-3">Transmission</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f1f5f8]">
                      {apps.map((a) => (
                        <tr key={a.id}>
                          <td className="py-3.5 pr-4 font-medium text-[#0d2b45]">
                            {a.candidate.full_name}
                          </td>
                          <td className="py-3.5 pr-4 font-semibold text-[#0d2b45]">
                            {a.officialScore != null ? `${a.officialScore.toFixed(1)} / 20` : "—"}
                          </td>
                          <td className="py-3.5 pr-4">
                            <StatusBadge status={a.status} />
                          </td>
                          <td className="py-3.5 text-xs">
                            <span className="text-[#5b6b7a]">
                              {a.transmitted_at
                                ? "Transmis à la DRH"
                                : a.officialScore != null
                                  ? "Prêt à transmettre"
                                  : "Pas encore évalué"}
                            </span>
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
      </div>

      <ConfirmModal
        open={Boolean(closeModalOffer)}
        onOpenChange={(open) => !open && setCloseModalOffer(null)}
        title="Clôturer définitivement l'offre"
        description="Cette action clôt définitivement l'offre et révoque immédiatement l'accès des évaluateurs opérationnels aux CV de cette campagne."
        confirmLabel="Clôturer et révoquer les accès"
        variant="destructive"
        requireReason
        reasonPlaceholder="Ex. Poste pourvu / Fin de campagne..."
        isLoading={closeMutation.isPending}
        onConfirm={(reason) => {
          if (!closeModalOffer) return;
          closeMutation.mutate({ id: closeModalOffer.id, reason });
        }}
      />

      <ConfirmModal
        open={unavailOpen}
        onOpenChange={setUnavailOpen}
        title="Signaler l'indisponibilité d'un évaluateur"
        description="Notifie immédiatement l'évaluateur interne (qui se chargera de reprogrammer les entretiens impactés)."
        confirmLabel="Signaler l'indisponibilité"
        requireReason
        reasonLabel="Évaluateur & créneau concerné"
        reasonPlaceholder="Ex. Mehdi indisponible mardi 14h–17h..."
        onConfirm={async (reason) => {
          await reportEvaluatorUnavailability({
            evaluator_id: "mock-operational_evaluator",
            start_at: new Date().toISOString(),
            end_at: new Date(Date.now() + 3600_000).toISOString(),
            reason,
          });
          setUnavailOpen(false);
          setBanner("Indisponibilité signalée — l'évaluateur interne a été notifié.");
        }}
      />
    </AppShell>
  );
}
