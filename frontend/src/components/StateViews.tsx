import { AlertTriangle, Clock, FileX2, Inbox, Lock, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

export function PageLoadingState({ label = "Chargement en cours…" }: { label?: string }) {
  return (
    <div className="flex flex-col gap-4 p-6">
      <div className="h-8 w-64 animate-pulse rounded-lg bg-slate-200/80" />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70" />
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70" />
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70" />
      </div>
      <div className="h-64 animate-pulse rounded-2xl bg-slate-200/60" />
      <p className="text-center text-xs text-[#5b6b7a]">{label}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  className,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#cbd5e1] bg-white px-6 py-12 text-center",
        className
      )}
    >
      <div className="mb-3 flex size-12 items-center justify-center rounded-full bg-[#e6f0f5] text-[#1e5a6e]">
        <Inbox className="size-6" />
      </div>
      <h3 className="text-base font-semibold text-[#0d2b45]">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-[#5b6b7a]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = "Une erreur est survenue",
  description = "Impossible de charger les données. Vérifiez votre connexion ou réessayez.",
  onRetry,
}: {
  title?: string;
  description?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-red-200 bg-red-50/70 px-6 py-10 text-center">
      <div className="mb-3 flex size-11 items-center justify-center rounded-full bg-white text-red-600 shadow-xs">
        <AlertTriangle className="size-5" />
      </div>
      <h3 className="text-base font-semibold text-red-900">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-red-800/80">{description}</p>
      {onRetry && (
        <Button onClick={onRetry} variant="outline" className="mt-4 border-red-200 bg-white text-red-700 hover:bg-red-50">
          <RefreshCw className="size-4" />
          Réessayer
        </Button>
      )}
    </div>
  );
}

export function Forbidden403View({
  title = "Accès restreint / Offre clôturée par le recruteur",
  description = "Cette offre a été clôturée ou ne fait pas partie de votre périmètre d'habilitation. L'accès des évaluateurs opérationnels aux CV est immédiatement révoqué à la clôture.",
  backTo = "/",
}: {
  title?: string;
  description?: string;
  backTo?: string;
}) {
  return (
    <div className="mx-auto max-w-xl rounded-2xl border border-slate-300 bg-white p-8 text-center doxa-card-shadow">
      <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-2xl bg-slate-100 text-[#0d2b45]">
        <Lock className="size-7" />
      </div>
      <span className="inline-flex items-center rounded-full border border-slate-300 bg-slate-100 px-3 py-0.5 text-xs font-semibold text-slate-700">
        HTTP 403 · Accès révoqué
      </span>
      <h2 className="mt-3 text-xl font-semibold text-[#0d2b45]">{title}</h2>
      <p className="mt-2 text-sm leading-relaxed text-[#5b6b7a]">{description}</p>
      <div className="mt-6 flex justify-center gap-3">
        <Link
          to={backTo}
          className="inline-flex h-9 items-center justify-center rounded-xl bg-[#1e5a6e] px-4 text-sm font-medium text-white hover:bg-[#17495a]"
        >
          Retour à mon espace
        </Link>
      </div>
    </div>
  );
}

export function Purged410View({
  title = "Candidature expirée / purgée",
  description = "Conformément à la politique de rétention légale de Doxa (conservation maximale : 1 an après évaluation), les pièces et données personnelles de cette candidature ont été purgées et anonymisées.",
  backTo,
}: {
  title?: string;
  description?: string;
  backTo?: string;
}) {
  return (
    <div className="mx-auto max-w-xl rounded-2xl border border-[#b7d4e6] bg-white p-8 text-center doxa-card-shadow">
      <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-2xl bg-[#e6f0f5] text-[#1e5a6e]">
        <FileX2 className="size-7" />
      </div>
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b7d4e6] bg-[#e6f0f5] px-3 py-0.5 text-xs font-semibold text-[#1e5a6e]">
        <Clock className="size-3.5" />
        HTTP 410 · Rétention 1 an dépassée
      </span>
      <h2 className="mt-3 text-xl font-semibold text-[#0d2b45]">{title}</h2>
      <p className="mt-2 text-sm leading-relaxed text-[#5b6b7a]">{description}</p>
      {backTo && (
        <Link
          to={backTo}
          className="mt-6 inline-flex h-9 items-center justify-center rounded-xl bg-[#1e5a6e] px-4 text-sm font-medium text-white hover:bg-[#17495a]"
        >
          Retour
        </Link>
      )}
    </div>
  );
}
