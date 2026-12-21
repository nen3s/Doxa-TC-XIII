import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "@/lib/utils";

type ToastVariant = "success" | "error" | "warning" | "info";

interface ToastItem {
  id: number;
  title: string;
  description?: string;
  variant: ToastVariant;
}

interface ToastContextValue {
  toast: (item: Omit<ToastItem, "id">) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

let toastSeq = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: number) => {
    setItems((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback(
    (item: Omit<ToastItem, "id">) => {
      toastSeq += 1;
      const id = toastSeq;
      setItems((prev) => [...prev, { ...item, id }]);
      setTimeout(() => dismiss(id), 4500);
    },
    [dismiss]
  );

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div
        className="pointer-events-none fixed bottom-4 right-4 z-[100] flex w-full max-w-sm flex-col gap-2"
        aria-live="polite"
      >
        {items.map((item) => {
          const Icon =
            item.variant === "success"
              ? CheckCircle2
              : item.variant === "error" || item.variant === "warning"
                ? AlertTriangle
                : Info;
          return (
            <div
              key={item.id}
              className={cn(
                "animate-doxa-in pointer-events-auto flex items-start gap-3 rounded-xl border bg-white p-3.5 shadow-lg",
                item.variant === "success" && "border-emerald-200",
                item.variant === "error" && "border-red-200",
                item.variant === "warning" && "border-amber-300 bg-amber-50",
                item.variant === "info" && "border-[#b7d4e6]"
              )}
            >
              <Icon
                className={cn(
                  "mt-0.5 size-4 shrink-0",
                  item.variant === "success" && "text-emerald-600",
                  item.variant === "error" && "text-red-600",
                  item.variant === "warning" && "text-amber-700",
                  item.variant === "info" && "text-[#1e5a6e]"
                )}
              />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-[#0d2b45]">{item.title}</p>
                {item.description && (
                  <p className="mt-0.5 text-xs leading-relaxed text-[#5b6b7a]">{item.description}</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                className="rounded-md p-0.5 text-[#5b6b7a] hover:bg-slate-100 hover:text-[#0d2b45]"
                aria-label="Fermer la notification"
              >
                <X className="size-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}
