import { cn } from "@/lib/utils";

export function DoxaMark({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "flex size-9 shrink-0 items-center justify-center rounded-[8px] bg-[#6ba7a0] shadow-xs",
        className
      )}
      aria-hidden="true"
    >
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="#0d2b45"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M7 4h4.5a6.5 6.5 0 0 1 0 13H7V4z" />
        <path d="M7 17v3" />
        <circle cx="11.5" cy="10.5" r="2" fill="#0d2b45" stroke="none" />
      </svg>
    </div>
  );
}

export function TopoPattern({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 260 160"
      fill="none"
      className={cn("pointer-events-none select-none", className)}
      aria-hidden="true"
    >
      <path
        d="M-20 82 C 30 60, 75 110, 128 84 C 175 62, 225 48, 280 76"
        stroke="#b7d4e6"
        strokeWidth="1.2"
        strokeOpacity="0.45"
      />
      <path
        d="M-20 100 C 36 78, 78 128, 132 102 C 180 78, 228 66, 280 94"
        stroke="#b7d4e6"
        strokeWidth="1.2"
        strokeOpacity="0.35"
      />
      <path
        d="M-20 118 C 40 96, 82 146, 136 120 C 185 96, 230 84, 280 112"
        stroke="#b7d4e6"
        strokeWidth="1.2"
        strokeOpacity="0.28"
      />
      <circle cx="202" cy="96" r="14" stroke="#b7d4e6" strokeWidth="1.2" strokeOpacity="0.45" />
      <circle cx="202" cy="96" r="3" fill="#6ba7a0" fillOpacity="0.7" />
    </svg>
  );
}
