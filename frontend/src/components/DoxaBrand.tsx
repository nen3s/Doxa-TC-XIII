import { Layers } from "lucide-react";

export function DoxaLogo({
  size = "md",
  showInternalBadge = false,
}: {
  size?: "md" | "lg";
  showInternalBadge?: boolean;
}) {
  return (
    <div className="flex items-center gap-2.5">
      <div
        className={`flex shrink-0 items-center justify-center rounded-lg bg-[#6ba7a0] text-[#0d2b45] shadow-xs ${
          size === "lg" ? "h-9 w-9" : "h-8 w-8"
        }`}
      >
        <Layers className={size === "lg" ? "h-5 w-5" : "h-4 w-4"} />
      </div>
      <span
        className={`font-semibold tracking-tight text-white lowercase ${
          size === "lg" ? "text-xl" : "text-base"
        }`}
      >
        doxa
      </span>
      {showInternalBadge && (
        <span className="ml-1 rounded-full border border-white/15 bg-white/10 px-2 py-0.5 text-[10px] font-medium tracking-wider text-[#b7d4e6] uppercase">
          INTERNE
        </span>
      )}
    </div>
  );
}

export function TopographicLines({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 280 120"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      <path
        d="M-20 85 C 40 60, 110 95, 175 68 C 225 48, 260 58, 300 72"
        stroke="#b7d4e6"
        strokeOpacity="0.22"
        strokeWidth="1"
      />
      <path
        d="M-20 98 C 45 72, 115 108, 180 80 C 230 60, 265 70, 300 84"
        stroke="#b7d4e6"
        strokeOpacity="0.18"
        strokeWidth="1"
      />
      <path
        d="M-20 110 C 50 86, 120 118, 185 92 C 235 72, 270 82, 300 96"
        stroke="#b7d4e6"
        strokeOpacity="0.14"
        strokeWidth="1"
      />
      <circle cx="205" cy="64" r="14" stroke="#b7d4e6" strokeOpacity="0.2" strokeWidth="1" />
      <circle cx="205" cy="64" r="2.5" fill="#f3d58d" fillOpacity="0.75" />
    </svg>
  );
}
