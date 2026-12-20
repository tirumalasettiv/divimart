import { type SelectHTMLAttributes, useId } from "react";

type Props = SelectHTMLAttributes<HTMLSelectElement> & { label: string };

export function SelectField({ label, ...select }: Props) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1 text-sm text-muted">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        className="h-12 w-full min-w-0 rounded-xl border-[1.5px] border-sand-deep bg-white px-3 text-[15px] font-medium text-ink"
        {...select}
      />
    </div>
  );
}
