import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Lock,
  Send,
  Sparkles,
  UserX,
} from "lucide-react";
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
import { AppShell } from "@/components/AppShell";
import { ConfirmModal } from "@/components/ConfirmModal";
import { DataTable, type Column } from "@/components/DataTable";
import { StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const CHANNELS: Array<{ value: SearchChannel; label: string }> = [
  { value: "INTERNAL", label: "Mobilité interne" },
  { value: "JOBBOARD", label: "Plateformes d'emploi" },
  { value: "NETWORK", label: "Réseaux professionnels" },
  { value: "AGENCY", label: "Cabinet spécialisé" },
];

const QUICK_REJECT_REASONS = [
  "Formation courte sans expérience projet",
  "Expérience insuffisante sur les indispensables",
  "Localisation incompatible",
];

export function RecruiterPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"portfolio" | "detail" | "screening" | "synthesis">("portfolio");
  const [selectedOfferId, setSelectedOfferId] = useState<string>("off-1");
  const [selectedApp, setSelectedApp] = useState<MockApplicationItem | null>(null);
  const [docTab, setDocTab] = useState<"CV" | "COVER_LETTER" | "DIPLOMA">("CV");
  const [closeModalOffer, setCloseModalOffer] = useState<JobOffer | null>(null);
  const [rejectTarget, setRejectTarget] = useState<MockApplicationItem | null>(null);
  const [unavailOpen, setUnavailOpen] = useState(false);
  const [unavailReason, setUnavailReason] = useState("");
  const [banner, setBanner] = useState<string | null>(null);

  // Offer & strategy edit state
  const [offerTitle, setOfferTitle] = useState("Analyste Données Bancaires");
  const [offerDesc, setOfferDesc] = useState(
    "Concevoir des tableaux de bord Power BI et fiabiliser les indicateurs de risque.",
  );
  const [selectedChannels, setSelectedChannels] = useState<SearchChannel[]>([
    "INTERNAL",
    "JOBBOARD",
  ]);
  const [strategyNotes, setStrategyNotes] = useState("");

  const offersQuery = useQuery({
    queryKey: ["recruiter-offers"],
    queryFn: () => listOffers(),
  });

  const appsQuery = useQuery({
    queryKey: ["recruiter-apps", selectedOfferId],
    queryFn: () => listOfferApplications(selectedOfferId),
  });

  const closeMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => closeOffer(id, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recruiter-offers"] });
      setCloseModalOffer(null);
      setBanner("Offre clôturée — l'accès des évaluateurs opérationnels aux CV est immédiatement révoqué.");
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
      queryClient.invalidateQueries({ queryKey: ["recruiter-apps", selectedOfferId] });
      setRejectTarget(null);
      setBanner(
        vars.decision === "PRESELECTED"
          ? "Candidature présélectionnée."
          : "Candidature écartée avec motif enregistré.",
      );
    },
  });

  const offers = offersQuery.data?.items ?? [];
  const apps = appsQuery.data?.items ?? [];
  const currentOffer = offers.find((o) => o.id === selectedOfferId) ?? offers[0];
  const activeApp = selectedApp ?? apps[0] ?? null;

  const offerColumns: Column<JobOffer>[] = [
    {
      key: "title",
      header: "Offre",
      sortable: true,
      sortValue: (o) => o.current_version?.title ?? "",
      render: (o) => (
        <div>
          <p className="font-medium text-slate-900">{o.current_version?.title ?? "Sans titre"}</p>
          <p className="text-xs text-slate-500">
            Version {o.current_version?.version_number ?? "v1.0"} ·{" "}
            {o.current_version?.locations.join(", ")}
          </p>
        </div>
      ),
    },
    {
      key: "status",
      header: "Statut",
      sortable: true,
      sortValue: (o) => o.status,
      render: (o) => <StatusBadge status={o.status} />,
    },
    {
      key: "actions",
      header: "Actions",
      render: (o) => (
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={(e) => {
              e.stopPropagation();
              setSelectedOfferId(o.id);
              setOfferTitle(o.current_version?.title ?? "");
              setOfferDesc(o.current_version?.description ?? "");
              setTab("screening");
            }}
          >
            Présélection
          </Button>
          {o.status === "OPEN" && (
            <Button
              type="button"
              size="sm"
              variant="destructive"
              onClick={(e) => {
                e.stopPropagation();
                setCloseModalOffer(o);
              }}
            >
              <Lock className="mr-1 h-3.5 w-3.5" />
              Clôturer l&apos;offre
            </Button>
          )}
        </div>
      ),
    },
  ];

  function toggleChannel(ch: SearchChannel) {
    setSelectedChannels((prev) =>
      prev.includes(ch) ? prev.filter((c) => c !== ch) : [...prev, ch],
    );
  }

  return (
    <AppShell title="Espace Recruteur">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              size="sm"
              variant={tab === "portfolio" ? "default" : "outline"}
              onClick={() => setTab("portfolio")}
            >
              Portefeuille ({offers.length})
            </Button>
            <Button
              type="button"
              size="sm"
              variant={tab === "detail" ? "default" : "outline"}
              onClick={() => setTab("detail")}
            >
              Fiche & Stratégie
            </Button>
            <Button
              type="button"
              size="sm"
              variant={tab === "screening" ? "default" : "outline"}
              onClick={() => setTab("screening")}
            >
              Présélection CV ({apps.length})
            </Button>
            <Button
              type="button"
              size="sm"
              variant={tab === "synthesis" ? "default" : "outline"}
              onClick={() => setTab("synthesis")}
            >
              Synthèse & DRH
            </Button>
          </div>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setUnavailOpen(true)}
          >
            <UserX className="mr-1.5 h-4 w-4 text-amber-600" />
            Signaler indisponibilité évaluateur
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

        {tab === "portfolio" && (
          <DataTable
            data={offers}
            columns={offerColumns}
            rowKey={(o) => o.id}
            searchPlaceholder="Rechercher une offre..."
            searchValue={(o) => `${o.current_version?.title ?? ""} ${o.status}`}
            isLoading={offersQuery.isLoading}
            onRowClick={(o) => {
              setSelectedOfferId(o.id);
              setTab("detail");
            }}
          />
        )}

        {tab === "detail" && currentOffer && (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle className="text-base">Fiche de poste versionnée</CardTitle>
                    <CardDescription>
                      Version actuelle : {currentOffer.current_version?.version_number ?? "v1.0"}
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    {currentOffer.current_version?.is_frozen && (
                      <Badge variant="secondary">Figée (évaluation démarrée)</Badge>
                    )}
                    <StatusBadge status={currentOffer.status} />
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex justify-end">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      setOfferDesc(
                        "Brouillon IA généré depuis le besoin validé : piloter la BI bancaire (Power BI, SQL), garantir la qualité des données et restituer aux équipes métiers.",
                      )
                    }
                  >
                    <Sparkles className="mr-1.5 h-4 w-4 text-indigo-600" />
                    Générer brouillon depuis le besoin
                  </Button>
                </div>
                <div className="space-y-1.5">
                  <Label>Intitulé</Label>
                  <Input value={offerTitle} onChange={(e) => setOfferTitle(e.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <Label>Description</Label>
                  <Textarea
                    rows={4}
                    value={offerDesc}
                    onChange={(e) => setOfferDesc(e.target.value)}
                  />
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={async () => {
                    await createOfferVersion(currentOffer.id, {
                      title: offerTitle,
                      description: offerDesc,
                      locations: currentOffer.current_version?.locations ?? ["Alger"],
                      qualifications: currentOffer.current_version?.qualifications ?? "",
                      conditions: currentOffer.current_version?.conditions ?? "CDI",
                    });
                    queryClient.invalidateQueries({ queryKey: ["recruiter-offers"] });
                    setBanner("Nouvelle version de fiche enregistrée.");
                  }}
                >
                  Enregistrer nouvelle version
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Stratégie de recherche (interne)</CardTitle>
                <CardDescription>
                  Sélectionnez les canaux puis soumettez à la DRH (aucune diffusion externe auto).
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-2 gap-2">
                  {CHANNELS.map((ch) => (
                    <label
                      key={ch.value}
                      className="flex cursor-pointer items-center gap-2 rounded-lg border p-2.5 text-xs"
                    >
                      <input
                        type="checkbox"
                        checked={selectedChannels.includes(ch.value)}
                        onChange={() => toggleChannel(ch.value)}
                      />
                      {ch.label}
                    </label>
                  ))}
                </div>
                <div className="space-y-1.5">
                  <Label>Justification</Label>
                  <Textarea
                    rows={3}
                    value={strategyNotes}
                    onChange={(e) => setStrategyNotes(e.target.value)}
                    placeholder="Précisez la priorité des canaux..."
                  />
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={async () => {
                    await submitStrategy(currentOffer.id, selectedChannels, strategyNotes);
                    queryClient.invalidateQueries({ queryKey: ["recruiter-offers"] });
                    setBanner("Stratégie soumise à la DRH pour validation.");
                  }}
                >
                  Soumettre à la DRH
                </Button>
              </CardContent>
            </Card>
          </div>
        )}

        {tab === "screening" && (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left list */}
            <div className="space-y-3 lg:col-span-5">
              {apps.map((app) => (
                <Card
                  key={app.id}
                  onClick={() => setSelectedApp(app)}
                  className={`cursor-pointer transition-colors ${
                    activeApp?.id === app.id ? "border-slate-900 ring-1 ring-slate-900" : ""
                  }`}
                >
                  <CardContent className="space-y-2 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-slate-900">{app.candidate.full_name}</p>
                        <p className="text-xs text-slate-500">{app.candidate.email}</p>
                      </div>
                      <StatusBadge status={app.status} />
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {(app.multiOfferCount ?? 1) > 1 && (
                        <Badge variant="outline" className="text-[11px]">
                          Multi-candidatures ({app.multiOfferCount})
                        </Badge>
                      )}
                      {app.ragWarning && (
                        <Badge
                          variant="outline"
                          className="border-amber-300 bg-amber-50 text-[11px] text-amber-900"
                        >
                          <AlertTriangle className="mr-1 h-3 w-3" />
                          Alerte IA
                        </Badge>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>

            {/* Right document viewer & actions */}
            <div className="lg:col-span-7">
              {activeApp ? (
                <Card>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <CardTitle className="text-base">{activeApp.candidate.full_name}</CardTitle>
                        <CardDescription>Dossier rattaché à l&apos;offre sélectionnée</CardDescription>
                      </div>
                      <StatusBadge status={activeApp.status} />
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className="flex gap-2">
                      {(["CV", "COVER_LETTER", "DIPLOMA"] as const).map((t) => (
                        <Button
                          key={t}
                          type="button"
                          size="sm"
                          variant={docTab === t ? "default" : "outline"}
                          onClick={() => setDocTab(t)}
                        >
                          <FileText className="mr-1 h-3.5 w-3.5" />
                          {t === "CV" ? "CV" : t === "COVER_LETTER" ? "Lettre" : "Diplôme"}
                        </Button>
                      ))}
                    </div>

                    {activeApp.ragWarning && (
                      <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                        <strong>Vigilance RAG :</strong> {activeApp.ragWarning}
                      </div>
                    )}

                    <div className="rounded-xl border bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
                      {docTab === "CV" ? (
                        <p>
                          {activeApp.cvExcerpt}{" "}
                          {activeApp.ragHighlight && (
                            <mark className="rounded bg-yellow-200 px-1 text-slate-900">
                              [{activeApp.ragHighlight}]
                            </mark>
                          )}
                        </p>
                      ) : (
                        <p className="text-xs text-slate-500">
                          Document {docTab === "COVER_LETTER" ? "Lettre de motivation" : "Diplôme"} disponible dans le dossier de candidature.
                        </p>
                      )}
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
                      >
                        Présélectionner
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="destructive"
                        onClick={() => setRejectTarget(activeApp)}
                      >
                        Écarter (motif obligatoire)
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
                      >
                        Demander avis Manager
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ) : null}
            </div>
          </div>
        )}

        {tab === "synthesis" && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Synthèse des évaluations & Transmission DRH</CardTitle>
              <CardDescription>
                Scores officiels calculés par le Backend — transmettez les dossiers évalués à la DRH.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {apps
                .filter((a) => a.officialScore != null)
                .map((a) => (
                  <div
                    key={a.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border p-4"
                  >
                    <div>
                      <p className="font-medium text-slate-900">{a.candidate.full_name}</p>
                      <p className="text-xs text-slate-500">
                        Score officiel : <strong>{a.officialScore} / 20</strong>
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={a.status} />
                      <Button
                        type="button"
                        size="sm"
                        onClick={async () => {
                          await transmitToDrh(a.id);
                          setBanner(`Dossier de ${a.candidate.full_name} transmis à la DRH.`);
                        }}
                      >
                        <Send className="mr-1.5 h-3.5 w-3.5" />
                        Transmettre à la DRH
                      </Button>
                    </div>
                  </div>
                ))}
            </CardContent>
          </Card>
        )}
      </div>

      {/* Close offer confirmation modal */}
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

      {/* Reject candidate with mandatory reason */}
      <ConfirmModal
        open={Boolean(rejectTarget)}
        onOpenChange={(open) => !open && setRejectTarget(null)}
        title={`Écarter ${rejectTarget?.candidate.full_name ?? ""}`}
        description={`Motifs rapides suggérés : ${QUICK_REJECT_REASONS.join(" · ")}`}
        confirmLabel="Confirmer le rejet"
        variant="destructive"
        requireReason
        reasonPlaceholder="Indiquez le motif obligatoire..."
        onConfirm={(reason) => {
          if (!rejectTarget) return;
          preselectMutation.mutate({
            id: rejectTarget.id,
            decision: "REJECTED",
            reason,
          });
        }}
      />

      {/* Report evaluator unavailability */}
      <ConfirmModal
        open={unavailOpen}
        onOpenChange={setUnavailOpen}
        title="Signaler l'indisponibilité d'un évaluateur"
        description="Notifie immédiatement l'évaluateur interne (qui se chargera de reprogrammer les entretiens impactés)."
        confirmLabel="Signaler l'indisponibilité"
        requireReason
        reasonLabel="Évaluateur & créneau concerné"
        reasonPlaceholder="Ex. Mehdi indisponible mardi 14h–17h (urgence projet)..."
        onConfirm={async (reason) => {
          await reportEvaluatorUnavailability({
            evaluator_id: "mock-operational_evaluator",
            start_at: new Date().toISOString(),
            end_at: new Date(Date.now() + 3600_000).toISOString(),
            reason: reason || unavailReason,
          });
          setUnavailReason("");
          setUnavailOpen(false);
          setBanner("Indisponibilité signalée — l'évaluateur interne a été notifié.");
        }}
      />
    </AppShell>
  );
}
