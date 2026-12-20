import { type InputHTMLAttributes, useId } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  prefix?: string;
  hint?: string;
};

export function TextField({ label, prefix, hint, ...input }: Props) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1 text-sm text-muted">
      <label htmlFor={id}>{label}</label>
      <div className="flex h-13 items-center gap-3 border-b-2 border-ink focus-within:border-brand">
        {prefix && <span className="text-xl">{prefix}</span>}
        <input
          id={id}
          aria-describedby={hint ? `${id}-hint` : undefined}
          className="h-full min-w-0 flex-1 bg-transparent text-xl font-medium text-ink outline-none focus-visible:shadow-none"
          {...input}
        />
      </div>
      {hint && (
        <span id={`${id}-hint`} className="text-xs">
          {hint}
        </span>
      )}
    </div>
  );
}
