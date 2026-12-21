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
          size === "lg" ? "text-[22px] leading-none" : "text-base"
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
      viewBox="0 0 640 240"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      {[0, 14, 28, 42, 56, 70, 84, 98, 112, 126].map((offset, idx) => (
        <path
          key={offset}
          d={`M-40 ${160 + offset * 0.6} C 80 ${120 + offset * 0.7}, 160 ${210 + offset * 0.45}, 270 ${145 + offset * 0.55} C 380 ${80 + offset * 0.6}, 470 ${10 + offset * 0.8}, 680 ${35 + offset * 0.75}`}
          stroke="#b7d4e6"
          strokeOpacity={0.22 - idx * 0.015}
          strokeWidth="1"
        />
      ))}
      <circle cx="470" cy="88" r="24" stroke="#b7d4e6" strokeOpacity="0.2" strokeWidth="1" />
      <circle cx="470" cy="88" r="14" stroke="#b7d4e6" strokeOpacity="0.28" strokeWidth="1" />
      <circle cx="470" cy="88" r="4.5" fill="#f3d58d" fillOpacity="0.9" />
    </svg>
  );
}
