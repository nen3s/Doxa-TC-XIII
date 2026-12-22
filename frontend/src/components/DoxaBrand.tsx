import doxaEmpileInverse from "@/assets/doxa-empile-inverse.svg";
import doxaLogoInverse from "@/assets/doxa-logo-inverse.svg";
import doxaLogoLight from "@/assets/doxa-logo.svg";

export function DoxaLogo({
  size = "md",
  layout = "row",
  darkText = false,
}: {
  size?: "md" | "lg";
  layout?: "row" | "stacked";
  darkText?: boolean;
}) {
  if (layout === "stacked") {
    return (
      <img
        src={doxaEmpileInverse}
        alt="Doxa"
        className={size === "lg" ? "h-16 w-auto" : "h-12 w-auto"}
      />
    );
  }

  return (
    <img
      src={darkText ? doxaLogoLight : doxaLogoInverse}
      alt="Doxa"
      className={size === "lg" ? "h-9 w-auto" : "h-8 w-auto"}
    />
  );
}

export function TopographicLines({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 640 200"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      <path
        d="M-20 140 C 100 100, 190 165, 310 120 C 420 80, 500 30, 660 55"
        stroke="#b7d4e6"
        strokeOpacity="0.18"
        strokeWidth="1"
      />
      <path
        d="M-20 162 C 110 122, 200 185, 320 140 C 430 100, 510 52, 660 77"
        stroke="#b7d4e6"
        strokeOpacity="0.12"
        strokeDasharray="4 4"
        strokeWidth="1"
      />
      <circle cx="445" cy="96" r="20" stroke="#b7d4e6" strokeOpacity="0.18" strokeWidth="1" />
      <circle cx="445" cy="96" r="3.5" fill="#f3d58d" fillOpacity="0.85" />
    </svg>
  );
}
