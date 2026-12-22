import doxaEmpileInverse from "@/assets/doxa-empile-inverse.svg";

export function DoxaLogo({
  size = "md",
  layout = "row",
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
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="210 212 780 741"
      fill="none"
      aria-label="Doxa"
      className={size === "lg" ? "h-9 w-auto" : "h-8 w-auto"}
    >
      <path
        fill="#6BA7A0"
        d="M232 212H502C425 250 359 390 359 540C359 710 445 877 528 877C558 877 576 860 576 828C576 796 566 759 553 720L498 560C475 492 463 460 463 410C463 302 545 212 645 212C833 212 990 375 990 575C990 778 828 950 645 953C715 917 786 785 786 620C786 440 702 287 610 287C584 287 565 305 565 335C565 372 577 425 599 480L655 640C670 683 678 715 678 750C678 862 598 953 490 953H232Q210 953 210 931V234Q210 212 232 212Z"
      />
    </svg>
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
