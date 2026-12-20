import type { ReactNode } from "react";

function Icon({ size, weight, children }: { size: number; weight: number; children: ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={weight}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="shrink-0"
    >
      {children}
    </svg>
  );
}

export const ArrowRight = ({ size = 18 }: { size?: number }) => (
  <Icon size={size} weight={2.4}>
    <path d="M5 12h14M13 6l6 6-6 6" />
  </Icon>
);

export const ArrowLeft = () => (
  <Icon size={22} weight={2}>
    <path d="M19 12H5M11 18l-6-6 6-6" />
  </Icon>
);

export const Plus = () => (
  <Icon size={14} weight={3}>
    <path d="M12 5v14M5 12h14" />
  </Icon>
);

export const Cross = () => (
  <Icon size={18} weight={2.2}>
    <path d="M6 6l12 12M18 6L6 18" />
  </Icon>
);

export const Truck = () => (
  <Icon size={12} weight={2.4}>
    <path d="M3 7h11v9H3z" />
    <path d="M14 10h4l3 3v3h-7" />
    <circle cx="7" cy="18" r="1.8" />
    <circle cx="17" cy="18" r="1.8" />
  </Icon>
);

export const Clock = ({ size = 22, weight = 2 }: { size?: number; weight?: number }) => (
  <Icon size={size} weight={weight}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3 2" />
  </Icon>
);

export const House = () => (
  <Icon size={22} weight={2}>
    <path d="M3 10l9-7 9 7v10a2 2 0 0 1-2 2h-4v-6H9v6H5a2 2 0 0 1-2-2z" />
  </Icon>
);

export const Person = () => (
  <Icon size={22} weight={2}>
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" />
  </Icon>
);

export const Bag = () => (
  <Icon size={22} weight={2}>
    <path d="M6 7h12l-1 13H7z" />
    <path d="M9 7a3 3 0 0 1 6 0" />
  </Icon>
);

export const Tick = () => (
  <svg width="48" height="48" viewBox="0 0 48 48" fill="none" aria-hidden="true">
    <g stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" className="text-brand">
      <circle cx="24" cy="24" r="23" strokeWidth="2" />
      <path d="M14 25l7 7 13-15" strokeWidth="2.4" />
    </g>
  </svg>
);

export const Leaf = () => (
  <svg width="32" height="32" viewBox="0 0 36 36" aria-hidden="true" className="shrink-0">
    <rect width="36" height="36" rx="11" className="fill-mango" />
    <path d="M11 25c0-8 5-14 15-15 0 9-5 15-13 15z" className="fill-brand" />
    <path d="M12 24l8-8" strokeWidth="2" strokeLinecap="round" className="stroke-mango" />
  </svg>
);
