import { cn } from "@/lib/cn";

/** The red pill with its arrow in a mango circle: the one main action of a screen. */
export const primaryPill = (className?: string) =>
  cn(
    "flex h-14 w-full shrink-0 items-center justify-between gap-3 rounded-full bg-brand pr-1.5 pl-6 text-left text-[17px] font-bold text-white shadow-button hover:bg-brand-dark disabled:opacity-60",
    className,
  );

export const outlinePill = (className?: string) =>
  cn(
    "flex h-13 w-full shrink-0 items-center justify-center rounded-full border-[1.5px] border-ink px-5 text-[15px] font-semibold text-ink disabled:opacity-60",
    className,
  );

export const textLink = (className?: string) =>
  cn(
    "inline-flex min-h-11 items-center justify-center text-sm font-semibold text-brand hover:text-brand-dark",
    className,
  );
