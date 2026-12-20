"use client";

import { useLocale, useTranslations } from "next-intl";
import { TextField } from "@/components/ui/text-field";
import type { RoundStop } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";
import type { OutcomeDraft } from "@/lib/outcome";

const RESULTS = ["delivered", "failed"] as const;
const MODES = ["cash", "upi"] as const;

export function OutcomeFields({
  stop,
  draft,
  onChange,
}: {
  stop: RoundStop;
  draft: OutcomeDraft;
  onChange: (draft: OutcomeDraft) => void;
}) {
  const t = useTranslations("rider.stop");
  const set = (change: Partial<OutcomeDraft>) => onChange({ ...draft, ...change });
  const hasRejected = Object.values(draft.rejected).some((qty) => qty > 0);
  return (
    <div className="flex flex-col gap-4">
      <Choice
        name="result"
        options={RESULTS.map((value) => ({ value, label: t(value) }))}
        chosen={draft.result}
        onChoose={(result) => set({ result })}
      />
      {draft.result === "failed" ? (
        <TextField
          label={t("reason")}
          required
          maxLength={500}
          value={draft.reason}
          onChange={(event) => set({ reason: event.target.value })}
        />
      ) : (
        <>
          <Items stop={stop} rejected={draft.rejected} onChange={(rejected) => set({ rejected })} />
          {stop.cod_due_paise > 0 && (
            <>
              <Choice
                name="mode"
                legend={t("mode")}
                options={MODES.map((value) => ({ value, label: t(value) }))}
                chosen={draft.mode}
                onChoose={(mode) => set({ mode })}
              />
              <TextField
                label={t("amount")}
                inputMode="decimal"
                required
                hint={
                  hasRejected
                    ? t("estimate")
                    : t("collect", { amount: formatPaise(stop.cod_due_paise) })
                }
                value={draft.amount}
                onChange={(event) => set({ amount: event.target.value })}
              />
              <TextField
                label={t("shortReason")}
                maxLength={500}
                value={draft.shortReason}
                onChange={(event) => set({ shortReason: event.target.value })}
              />
            </>
          )}
          <TextField
            label={t("signer")}
            required
            maxLength={80}
            value={draft.signer}
            onChange={(event) => set({ signer: event.target.value })}
          />
        </>
      )}
    </div>
  );
}

function Items({
  stop,
  rejected,
  onChange,
}: {
  stop: RoundStop;
  rejected: Record<string, number>;
  onChange: (rejected: Record<string, number>) => void;
}) {
  const t = useTranslations("rider.stop");
  const locale = useLocale();
  const step =
    "flex size-11 items-center justify-center rounded-full border-[1.5px] border-ink text-xl font-bold disabled:opacity-30";
  return (
    <section>
      <div className="flex justify-between text-sm text-muted">
        <h3>{t("items")}</h3>
        <span>{t("rejected")}</span>
      </div>
      <ul className="divide-y divide-sand">
        {stop.items.map((item) => {
          const count = rejected[item.id] ?? 0;
          const name = `${nameOf(item, locale)}, ${packOf(item, locale)}`;
          const change = (qty: number) => onChange({ ...rejected, [item.id]: qty });
          return (
            <li key={item.id} className="flex items-center justify-between gap-3 py-2">
              <span className="min-w-0">
                <span className="font-semibold">
                  {item.qty} × {nameOf(item, locale)}
                </span>
                <span className="block text-sm text-muted">{packOf(item, locale)}</span>
              </span>
              <span className="flex shrink-0 items-center gap-2">
                <button
                  type="button"
                  aria-label={t("less", { name })}
                  disabled={count === 0}
                  onClick={() => change(count - 1)}
                  className={step}
                >
                  −
                </button>
                <span className="w-6 text-center text-lg font-bold tabular-nums">{count}</span>
                <button
                  type="button"
                  aria-label={t("more", { name })}
                  disabled={count === item.qty}
                  onClick={() => change(count + 1)}
                  className={step}
                >
                  +
                </button>
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Choice<T extends string>({
  name,
  legend,
  options,
  chosen,
  onChoose,
}: {
  name: string;
  legend?: string;
  options: { value: T; label: string }[];
  chosen: T;
  onChoose: (value: T) => void;
}) {
  return (
    <fieldset>
      {legend && <legend className="pb-1 text-sm text-muted">{legend}</legend>}
      <div className="grid grid-cols-2 gap-2">
        {options.map(({ value, label }) => (
          <label
            key={value}
            className={cn(
              "flex h-13 cursor-pointer items-center justify-center gap-2 rounded-2xl border-[1.5px] border-sand-deep bg-white font-semibold",
              value === chosen && "border-ink bg-mango",
            )}
          >
            <input
              type="radio"
              name={name}
              checked={value === chosen}
              onChange={() => onChoose(value)}
              className="accent-ink"
            />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
