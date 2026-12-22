import type { ReactNode } from "react";
import { AlertTriangle, Clock, Inbox, Lock, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

export function LoadingState({ label = "Chargement en cours..." }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-[#e2e8f0] bg-white p-10 text-center">
      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#e2e8f0] border-t-[#1e5a6e]" />
      <p className="text-sm text-[#5b6b7a]">{label}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-dashed border-[#cbd5e1] bg-white p-10 text-center">
      <Inbox className="h-8 w-8 text-[#94a3b8]" />
      <h3 className="text-sm font-semibold text-[#0d2b45]">{title}</h3>
      {description && <p className="max-w-md text-xs text-[#5b6b7a]">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message = "Connexion interrompue ou délai IA dépassé.",
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-red-200 bg-red-50/70 p-8 text-center">
      <AlertTriangle className="h-7 w-7 text-red-600" />
      <p className="text-sm font-medium text-red-900">{message}</p>
      {onRetry && (
        <Button
          variant="outline"
          size="sm"
          onClick={onRetry}
          className="gap-1.5 rounded-xl bg-white text-[#0d2b45]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Réessayer la requête
        </Button>
      )}
    </div>
  );
}

export function Forbidden403View({
  title = "Accès restreint",
  description = "Vous n'avez pas l'autorisation d'accéder à cette ressource, ou l'offre a été clôturée par le recruteur (accès évaluateurs révoqué).",
  backTo = "/login",
}: {
  title?: string;
  description?: string;
  backTo?: string;
}) {
  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <div className="max-w-md space-y-3 rounded-2xl border border-[#e2e8f0] bg-white p-8 text-center shadow-xs">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-[#eef3f7] text-[#0d2b45]">
          <Lock className="h-5 w-5" />
        </div>
        <p className="text-xs font-semibold tracking-wide text-[#5b6b7a] uppercase">Erreur 403</p>
        <h2 className="text-lg font-semibold text-[#0d2b45]">{title}</h2>
        <p className="text-sm text-[#5b6b7a]">{description}</p>
        <div className="pt-2">
          <Link
            to={backTo}
            className="inline-flex h-9 items-center justify-center rounded-xl bg-[#1e5a6e] px-4 text-sm font-medium text-white hover:bg-[#164656]"
          >
            Retour à mon espace
          </Link>
        </div>
      </div>
    </div>
  );
}

export function Expired410View({
  title = "Candidature expirée ou purgée",
  description = "Conformément à la politique de rétention Doxa (conservation maximale de 1 an), ce dossier n'est plus accessible.",
}: {
  title?: string;
  description?: string;
}) {
  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <div className="max-w-md space-y-3 rounded-2xl border border-[#f4d078] bg-[#fef7e0]/70 p-8 text-center">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-amber-100 text-amber-800">
          <Clock className="h-5 w-5" />
        </div>
        <p className="text-xs font-semibold tracking-wide text-amber-700 uppercase">Erreur 410</p>
        <h2 className="text-lg font-semibold text-[#0d2b45]">{title}</h2>
        <p className="text-sm text-[#5b6b7a]">{description}</p>
      </div>
    </div>
  );
}
