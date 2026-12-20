"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useState } from "react";
import { Card } from "@/components/admin/card";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { CheckField } from "@/components/ui/check-field";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { Schedule, ShopSettings } from "@/lib/api/types";
import { formatDay, parseRupees, rupeesField } from "@/lib/format";
import { useLoaded } from "@/lib/use-loaded";

const WEEKDAYS = ["0", "1", "2", "3", "4", "5", "6"] as const;

async function loadAll(): Promise<Result<{ settings: ShopSettings; schedule: Schedule }>> {
  const [settings, schedule] = await Promise.all([
    settle(api.GET("/api/v1/admin/settings")),
    settle(api.GET("/api/v1/admin/schedule")),
  ]);
  if (!settings.ok) return settings;
  if (!schedule.ok) return schedule;
  return { ok: true, data: { settings: settings.data, schedule: schedule.data } };
}

export function SettingsScreen() {
  const t = useTranslations("admin.settings");
  const { result, reload } = useLoaded(loadAll);
  return (
    <>
      <h1 className="pb-4 text-2xl font-bold tracking-tight">{t("title")}</h1>
      {result === null && <Loading />}
      {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
      {result?.ok && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <ShopForm saved={result.data.settings} />
          <ScheduleForm saved={result.data.schedule} />
        </div>
      )}
    </>
  );
}

/** A form that says whether its change was saved. Editing it again takes that message away. */
function SavingForm({
  save,
  children,
}: {
  save: () => Promise<Result<unknown>>;
  children: ReactNode;
}) {
  const t = useTranslations("admin.settings");
  const [outcome, setOutcome] = useState<Result<unknown> | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setIsBusy(true);
    setOutcome(await save());
    setIsBusy(false);
  }

  return (
    <form onSubmit={submit} onChange={() => setOutcome(null)} className="flex flex-col gap-4">
      {children}
      <Notice problem={outcome && !outcome.ok ? outcome.problem : null} />
      <p role="status" className="text-sm font-semibold text-leaf empty:hidden">
        {outcome?.ok && t("saved")}
      </p>
      <button type="submit" disabled={isBusy} className={outlinePill()}>
        {t("save")}
      </button>
    </form>
  );
}

function ShopForm({ saved }: { saved: ShopSettings }) {
  const t = useTranslations("admin.settings");
  const [form, setForm] = useState(saved);
  const [freeFrom, setFreeFrom] = useState(rupeesField(saved.delivery_fee_free_from_paise));
  const number = (
    name: "delivery_fee_percent" | "proof_retention_months" | "location_mismatch_metres",
  ) => ({
    type: "number",
    inputMode: "numeric" as const,
    required: true,
    value: form[name],
    onChange: (event: { target: HTMLInputElement }) =>
      setForm({ ...form, [name]: event.target.valueAsNumber || 0 }),
  });

  const save = () =>
    settle(
      api.PUT("/api/v1/admin/settings", {
        body: {
          ...form,
          delivery_fee_free_from_paise: parseRupees(freeFrom) ?? form.delivery_fee_free_from_paise,
        },
      }),
    );

  return (
    <SavingForm save={save}>
      <Card title={t("fee")}>
        <TextField
          label={t("freeFrom")}
          inputMode="decimal"
          required
          pattern="\d{1,7}(\.\d{1,2})?"
          value={freeFrom}
          onChange={(event) => setFreeFrom(event.target.value)}
        />
        <TextField label={t("percent")} min={0} max={100} {...number("delivery_fee_percent")} />
      </Card>
      <Card title={t("shop")}>
        <CheckField
          label={t("onlineCheckout")}
          hint={t("onlineCheckoutHint")}
          checked={form.is_online_checkout_on}
          onChange={(event) => setForm({ ...form, is_online_checkout_on: event.target.checked })}
        />
        <CheckField
          label={t("telugu")}
          checked={form.is_telugu_on}
          onChange={(event) => setForm({ ...form, is_telugu_on: event.target.checked })}
        />
      </Card>
      <Card title={t("proof")}>
        <TextField label={t("retention")} min={1} max={120} {...number("proof_retention_months")} />
        <TextField label={t("mismatch")} min={1} {...number("location_mismatch_metres")} />
      </Card>
    </SavingForm>
  );
}

function ScheduleForm({ saved }: { saved: Schedule }) {
  const t = useTranslations("admin.settings");
  const locale = useLocale();
  const [form, setForm] = useState(saved);
  const [holiday, setHoliday] = useState("");
  const days = WEEKDAYS.map((day) => (
    <option key={day} value={day}>
      {t(`days.${day}`)}
    </option>
  ));

  return (
    <SavingForm save={() => settle(api.PUT("/api/v1/admin/schedule", { body: form }))}>
      <Card title={t("schedule")}>
        <p className="pb-3 text-sm text-muted">{t("scheduleHint")}</p>
        <div className="flex flex-col gap-3">
          <SelectField
            label={t("cutoffDay")}
            value={form.cutoff_weekday}
            onChange={(event) => setForm({ ...form, cutoff_weekday: Number(event.target.value) })}
          >
            {days.slice(0, 6)}
          </SelectField>
          <TextField
            label={t("cutoffTime")}
            type="time"
            required
            value={form.cutoff_time.slice(0, 5)}
            onChange={(event) => setForm({ ...form, cutoff_time: `${event.target.value}:00` })}
          />
          <SelectField
            label={t("deliveryDay")}
            value={form.delivery_weekday}
            onChange={(event) => setForm({ ...form, delivery_weekday: Number(event.target.value) })}
          >
            {days.slice(1).map((day) => day)}
          </SelectField>
          <h3 className="pt-2 font-semibold">{t("holidays")}</h3>
          <ul>
            {form.holidays.map((day) => (
              <li key={day} className="flex items-center justify-between">
                {formatDay(day, locale)} {day.slice(0, 4)}
                <button
                  type="button"
                  aria-label={t("remove", { day: formatDay(day, locale) })}
                  onClick={() =>
                    setForm({ ...form, holidays: form.holidays.filter((other) => other !== day) })
                  }
                  className={textLink()}
                >
                  ✕
                </button>
              </li>
            ))}
          </ul>
          <div className="flex items-end gap-3">
            <TextField
              label={t("addHoliday")}
              type="date"
              value={holiday}
              onChange={(event) => setHoliday(event.target.value)}
            />
            <button
              type="button"
              disabled={!holiday || form.holidays.includes(holiday)}
              onClick={() => {
                setForm({ ...form, holidays: [...form.holidays, holiday].toSorted() });
                setHoliday("");
              }}
              className={textLink("disabled:opacity-60")}
            >
              {t("add")}
            </button>
          </div>
        </div>
      </Card>
    </SavingForm>
  );
}
