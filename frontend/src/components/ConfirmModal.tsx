import { useState } from "react";
import { AlertTriangle, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface ConfirmModalProps {
  open: boolean;
  onClose: () => void;
  onConfirm: (reason: string) => void | Promise<void>;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: "primary" | "amber" | "destructive";
  requireReason?: boolean;
  reasonLabel?: string;
  reasonPlaceholder?: string;
  loading?: boolean;
}

export function ConfirmModal({
  open,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = "Confirmer",
  cancelLabel = "Annuler",
  variant = "primary",
  requireReason = false,
  reasonLabel = "Motif / commentaire",
  reasonPlaceholder = "Précisez la raison de cette décision…",
  loading = false,
}: ConfirmModalProps) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleClose = () => {
    setReason("");
    setError(null);
    onClose();
  };

  const handleSubmit = async () => {
    if (requireReason && !reason.trim()) {
      setError("Ce motif est obligatoire.");
      return;
    }
    setError(null);
    await onConfirm(reason.trim());
    setReason("");
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0d2b45]/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="doxa-modal-title"
    >
      <div className="animate-doxa-in w-full max-w-lg rounded-2xl border border-[#e2e8f0] bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div
              className={cn(
                "flex size-10 shrink-0 items-center justify-center rounded-xl",
                variant === "destructive" && "bg-red-100 text-red-700",
                variant === "amber" && "bg-[#fef3c7] text-[#92400e]",
                variant === "primary" && "bg-[#e6f0f5] text-[#1e5a6e]"
              )}
            >
              <AlertTriangle className="size-5" />
            </div>
            <div>
              <h3 id="doxa-modal-title" className="text-lg font-semibold text-[#0d2b45]">
                {title}
              </h3>
              <p className="mt-1 text-sm leading-relaxed text-[#5b6b7a]">{description}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleClose}
            className="rounded-lg p-1 text-[#5b6b7a] hover:bg-slate-100"
            aria-label="Fermer"
          >
            <X className="size-4" />
          </button>
        </div>

        {(requireReason || variant !== "primary") && (
          <div className="mt-4">
            <label className="mb-1.5 block text-sm font-medium text-[#0d2b45]">
              {reasonLabel} {requireReason && <span className="text-red-600">*</span>}
            </label>
            <textarea
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={reasonPlaceholder}
              className="w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 py-2 text-sm text-[#0d2b45] outline-none focus:border-[#1e5a6e] focus:bg-white focus:ring-2 focus:ring-[#1e5a6e]/15"
            />
            {error && <p className="mt-1 text-xs font-medium text-red-600">{error}</p>}
          </div>
        )}

        <div className="mt-6 flex items-center justify-end gap-2.5">
          <Button type="button" variant="outline" onClick={handleClose} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button
            type="button"
            onClick={handleSubmit}
            disabled={loading}
            className={cn(
              "rounded-xl px-4 text-white",
              variant === "destructive" && "bg-red-600 hover:bg-red-700",
              variant === "amber" && "bg-amber-600 hover:bg-amber-700",
              variant === "primary" && "bg-[#1e5a6e] hover:bg-[#17495a]"
            )}
          >
            {loading ? "Traitement…" : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
