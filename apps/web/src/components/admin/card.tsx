import type { ReactNode } from "react";

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0 rounded-2xl border border-sand bg-white p-4">
      <h2 className="pb-2 text-lg font-bold tracking-tight">{title}</h2>
      {children}
    </section>
  );
}

/** One label and its value, inside a `<dl>`. */
export function Line({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-3 py-1">
      <dt className="text-muted">{label}</dt>
      <dd className="tabular-nums">{children}</dd>
    </div>
  );
}

export function Flag({ children }: { children: ReactNode }) {
  return (
    <span className="inline-block rounded-full bg-blush px-2.5 py-0.5 text-[13px] font-semibold text-brand-dark">
      {children}
    </span>
  );
}
