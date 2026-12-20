"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useState } from "react";
import { Card, Line } from "@/components/admin/card";
import { PagedList } from "@/components/admin/paged-list";
import { textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { AuditEntry, WeeklyReport } from "@/lib/api/types";
import { formatDay, formatDayTime, formatPaise } from "@/lib/format";
import { nameOf, villageOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";
import { useQueryFilters } from "@/lib/use-query-filters";

const loadSlots = () => settle(api.GET("/api/v1/admin/orders/filters"));

export function ReportsScreen() {
  const t = useTranslations("admin");
  const locale = useLocale();
  const { filters, change } = useQueryFilters<"slot_id">();
  const { result, reload } = useLoaded(loadSlots);
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  const { slots } = result.data;
  const chosen =
    filters.get("slot_id") ??
    (slots.find(({ status }) => status === "completed" || status === "dispatched") ?? slots[0])?.id;
  return (
    <>
      <h1 className="pb-4 text-2xl font-bold tracking-tight">{t("reports.title")}</h1>
      <SelectField
        label={t("delivery.choose")}
        value={chosen ?? ""}
        onChange={(event) => change("slot_id", event.target.value)}
      >
        {slots.map((slot) => (
          <option key={slot.id} value={slot.id}>
            {formatDay(slot.delivery_date, locale)} · {t(`delivery.status.${slot.status}`)}
          </option>
        ))}
      </SelectField>
      {chosen && <Weekly key={chosen} slotId={chosen} />}
      <Audit />
    </>
  );
}

function Weekly({ slotId }: { slotId: string }) {
  const query = { params: { query: { slot_id: slotId } } };
  const load = useCallback(
    () =>
      settle(api.GET("/api/v1/admin/reports/weekly", { params: { query: { slot_id: slotId } } })),
    [slotId],
  );
  const t = useTranslations("admin.reports");
  const { result, reload } = useLoaded(load);
  const { run, problem, isBusy } = useAction();
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;

  /** Fetched with the access token, which a plain link could not carry. */
  const download = () =>
    run(
      () => settle(api.GET("/api/v1/admin/reports/weekly.csv", { ...query, parseAs: "blob" })),
      (file) => {
        const url = URL.createObjectURL(file as unknown as Blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `divimart-${result.data.delivery_date}.csv`;
        link.click();
        URL.revokeObjectURL(url);
      },
    );

  return (
    <div className="pt-4">
      <Numbers report={result.data} />
      <button type="button" disabled={isBusy} onClick={download} className={textLink()}>
        {t("download")}
      </button>
      <Notice problem={problem} />
    </div>
  );
}

function Numbers({ report }: { report: WeeklyReport }) {
  const t = useTranslations("admin.reports");
  const locale = useLocale();
  return (
    <div className="grid items-start gap-4 lg:grid-cols-3">
      <Card title={t("title")}>
        <dl>
          <Line label={t("orders")}>{report.order_count}</Line>
          <Line label={t("delivered")}>{report.delivered_count}</Line>
          <Line label={t("goods")}>{formatPaise(report.goods_paise)}</Line>
          <Line label={t("fees")}>{formatPaise(report.fees_paise)}</Line>
          <Line label={t("online")}>{formatPaise(report.online_paise)}</Line>
          <Line label={t("cod")}>{formatPaise(report.cod_paise)}</Line>
          <Line label={t("refunded")}>{formatPaise(report.refunded_paise)}</Line>
          <Line label={t("short")}>{report.short_item_count}</Line>
          <Line label={t("complaints")}>{report.complaint_count}</Line>
        </dl>
      </Card>
      <Card title={t("villages")}>
        <dl>
          {report.villages.map((village) => (
            <Line key={village.village_en} label={villageOf(village, locale)}>
              {formatPaise(village.sales_paise)}
              <span className="block text-right text-sm text-muted">
                {t("orderCount", { count: village.order_count })}
                {village.cod_failure_count > 0 &&
                  ` · ${t("failures", { count: village.cod_failure_count })}`}
              </span>
            </Line>
          ))}
        </dl>
      </Card>
      <Card title={t("categories")}>
        <dl>
          {report.categories.map((category) => (
            <Line key={category.name_en} label={nameOf(category, locale)}>
              {formatPaise(category.sales_paise)}
            </Line>
          ))}
        </dl>
      </Card>
    </div>
  );
}

function Audit() {
  const t = useTranslations("admin.reports");
  const tOrders = useTranslations("admin.orders");
  const [action, setAction] = useState("");
  const load = useCallback(
    (cursor?: string) =>
      settle(
        api.GET("/api/v1/admin/audit-log", {
          params: { query: { action: action || undefined, cursor, limit: 20 } },
        }),
      ),
    [action],
  );
  return (
    <section className="pt-8">
      <h2 className="text-lg font-bold">{t("audit")}</h2>
      <div className="max-w-md py-3">
        <TextField
          label={t("action")}
          autoComplete="off"
          maxLength={80}
          onChange={(event) => setAction(event.target.value.trim())}
        />
      </div>
      <PagedList key={action} load={load} empty={t("auditEmpty")} more={tOrders("more")}>
        {(entry) => <Entry entry={entry} />}
      </PagedList>
    </section>
  );
}

function Entry({ entry }: { entry: AuditEntry }) {
  const t = useTranslations("admin.reports");
  const locale = useLocale();
  const names = [
    ...new Set([...Object.keys(entry.before ?? {}), ...Object.keys(entry.after ?? {})]),
  ];
  const show = (value: unknown) => (value === undefined || value === null ? "–" : String(value));
  return (
    <div className="px-4 py-3 text-sm">
      <p className="flex flex-wrap justify-between gap-x-3">
        <strong>{entry.action}</strong>
        <span className="text-muted">
          {entry.actor_name ?? entry.actor_role ?? t("system")} ·{" "}
          {formatDayTime(entry.happened_at, locale)}
        </span>
      </p>
      {names.map((name) => (
        <p key={name} className="break-all text-muted">
          {name}: {entry.before && `${show(entry.before[name])} → `}
          {show(entry.after?.[name])}
        </p>
      ))}
    </div>
  );
}
