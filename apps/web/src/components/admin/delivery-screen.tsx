"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useState } from "react";
import { Card, Line } from "@/components/admin/card";
import { ManifestPhotos } from "@/components/admin/manifest-photos";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { Batch, Fulfilment, OrderFilters, Rider } from "@/lib/api/types";
import { formatDay, formatPaise, parseRupees } from "@/lib/format";
import { useAction } from "@/lib/use-action";
import { useIntentKey } from "@/lib/use-intent-key";
import { useLoaded } from "@/lib/use-loaded";
import { useQueryFilters } from "@/lib/use-query-filters";

type Choices = { slots: OrderFilters["slots"]; riders: Rider[] };

async function loadChoices(): Promise<Result<Choices>> {
  const [filters, riders] = await Promise.all([
    settle(api.GET("/api/v1/admin/orders/filters")),
    settle(api.GET("/api/v1/admin/riders")),
  ]);
  if (!filters.ok) return filters;
  if (!riders.ok) return riders;
  return { ok: true, data: { slots: filters.data.slots, riders: riders.data } };
}

export function DeliveryScreen() {
  const t = useTranslations("admin.delivery");
  const locale = useLocale();
  const { filters, change } = useQueryFilters<"slot_id">();
  const { result, reload } = useLoaded(loadChoices);

  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  const { slots, riders } = result.data;
  // The work is on the delivery that closed last, not on the one still taking orders.
  const chosen = filters.get("slot_id") ?? slots.find((slot) => slot.status !== "open")?.id;
  return (
    <>
      <h1 className="pb-4 text-2xl font-bold tracking-tight">{t("title")}</h1>
      <SelectField
        label={t("choose")}
        value={chosen ?? ""}
        onChange={(event) => change("slot_id", event.target.value)}
      >
        {!chosen && <option value="" />}
        {slots.map((slot) => (
          <option key={slot.id} value={slot.id}>
            {formatDay(slot.delivery_date, locale)} · {t(`status.${slot.status}`)}
          </option>
        ))}
      </SelectField>
      {chosen ? (
        <SlotWork key={chosen} slotId={chosen} riders={riders} />
      ) : (
        <p className="py-6 text-muted">{t("none")}</p>
      )}
    </>
  );
}

function SlotWork({ slotId, riders }: { slotId: string; riders: Rider[] }) {
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/admin/slots/{slot_id}/fulfilment", {
          params: { path: { slot_id: slotId } },
        }),
      ),
    [slotId],
  );
  const { result, reload } = useLoaded(load);
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  return <Work work={result.data} riders={riders} onChanged={reload} />;
}

function Work({
  work,
  riders,
  onChanged,
}: {
  work: Fulfilment;
  riders: Rider[];
  onChanged: () => void;
}) {
  const t = useTranslations();
  const { run, problem, isBusy } = useAction();
  const path = { params: { path: { slot_id: work.slot_id } } };
  const isOpen = work.slot_status === "open";
  const toPack = work.order_counts.find(({ status }) => status === "locked")?.count ?? 0;
  return (
    <div className="flex flex-col gap-4 pt-5">
      {isOpen && (
        <p className="rounded-2xl bg-mango-soft px-4 py-3 text-sm font-semibold">
          {t("admin.delivery.provisional")}
        </p>
      )}
      <Card title={t("admin.delivery.orders")}>
        <dl>
          {work.order_counts.map(({ status, count }) => (
            <Line key={status} label={t(`orders.status.${status}`)}>
              {count}
            </Line>
          ))}
        </dl>
        <div className="flex flex-wrap gap-x-5">
          <Link href={`/admin/slots/${work.slot_id}/pick-list`} className={textLink()}>
            {t("admin.delivery.pickList")}
          </Link>
          <Link href={`/admin/slots/${work.slot_id}/packing-slips`} className={textLink()}>
            {t("admin.delivery.slips")}
          </Link>
          <Link href={`/admin/orders?slot_id=${work.slot_id}`} className={textLink()}>
            {t("admin.orders.title")}
          </Link>
        </div>
        {toPack > 0 && (
          <>
            <p className="pt-2 pb-3 text-sm text-muted">{t("admin.delivery.packHint")}</p>
            <button
              type="button"
              disabled={isBusy}
              onClick={() =>
                run(() => settle(api.POST("/api/v1/admin/slots/{slot_id}/pack", path)), onChanged)
              }
              className={outlinePill()}
            >
              {t("admin.delivery.packAll", { count: toPack })}
            </button>
          </>
        )}
      </Card>
      <Notice problem={problem} />
      {!isOpen && (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-bold tracking-tight">{t("admin.delivery.rounds")}</h2>
          {work.unassigned_count > 0 && (
            <>
              <p>{t("admin.delivery.unassigned", { count: work.unassigned_count })}</p>
              <button
                type="button"
                disabled={isBusy}
                onClick={() =>
                  run(
                    () => settle(api.POST("/api/v1/admin/slots/{slot_id}/batches", path)),
                    onChanged,
                  )
                }
                className={outlinePill()}
              >
                {t(work.batches.length ? "admin.delivery.update" : "admin.delivery.build")}
              </button>
            </>
          )}
          <div className="grid items-start gap-4 lg:grid-cols-2">
            {work.batches.map((batch) => (
              <BatchCard key={batch.id} batch={batch} riders={riders} onChanged={onChanged} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function BatchCard({
  batch,
  riders,
  onChanged,
}: {
  batch: Batch;
  riders: Rider[];
  onChanged: () => void;
}) {
  const t = useTranslations("admin.delivery");
  const { run, problem, isBusy } = useAction();
  const path = { params: { path: { batch_id: batch.id } } };
  return (
    <Card title={t("route", { code: batch.route_code })}>
      <p>
        {t(`batch.${batch.status}`)} · {t("stops", { count: batch.stop_count })}
        {batch.status === "out" && ` · ${t("left", { count: batch.pending_count })}`}
        {batch.failed_count > 0 && ` · ${t("failed", { count: batch.failed_count })}`}
      </p>
      {batch.conflict_count > 0 && (
        <p role="alert" className="mt-2 rounded-2xl bg-blush px-4 py-3 text-sm text-brand-dark">
          {t("conflict", { count: batch.conflict_count })}
        </p>
      )}
      <dl className="py-2">
        <Line label={t("due")}>{formatPaise(batch.cod_due_paise)}</Line>
        {batch.status !== "planned" && (
          <>
            <Line label={t("cash")}>{formatPaise(batch.cash_collected_paise)}</Line>
            <Line label={t("upi")}>{formatPaise(batch.upi_collected_paise)}</Line>
            <Line label={t("rider")}>{batch.rider_name}</Line>
          </>
        )}
      </dl>
      <Link href={`/admin/batches/${batch.id}/manifest`} className={textLink()}>
        {t("manifest")}
      </Link>
      {batch.status === "planned" && (
        <div className="flex flex-col gap-3 pt-2">
          {riders.length === 0 ? (
            <p className="text-sm text-muted">{t("noRiders")}</p>
          ) : (
            <SelectField
              label={t("rider")}
              value={batch.rider_id ?? ""}
              onChange={(event) => {
                const rider_id = event.target.value;
                void run(
                  () =>
                    settle(
                      api.PATCH("/api/v1/admin/batches/{batch_id}", {
                        ...path,
                        body: { rider_id },
                      }),
                    ),
                  onChanged,
                );
              }}
            >
              <option value="" disabled>
                {t("chooseRider")}
              </option>
              {riders.map((rider) => (
                <option key={rider.id} value={rider.id}>
                  {rider.name ?? t("unnamed", { mobile: rider.mobile_masked })}
                </option>
              ))}
            </SelectField>
          )}
          <button
            type="button"
            disabled={isBusy || !batch.rider_id}
            onClick={() =>
              run(
                () => settle(api.POST("/api/v1/admin/batches/{batch_id}/dispatch", path)),
                onChanged,
              )
            }
            className={outlinePill()}
          >
            {t("dispatch")}
          </button>
        </div>
      )}
      <Notice problem={problem} />
      {batch.status !== "planned" && <ManifestPhotos batch={batch} onChanged={onChanged} />}
      {batch.status === "out" && batch.pending_count === 0 && (
        <CountMoney batch={batch} onChanged={onChanged} />
      )}
      {batch.handover && (
        <dl className="border-t border-sand pt-2">
          <Line label={t("received")}>
            {formatPaise(batch.handover.cash_received_paise + batch.handover.upi_received_paise)}
          </Line>
          <Line label={t("variance")}>{formatPaise(batch.handover.variance_paise)}</Line>
          {batch.handover.note && <Line label={t("note")}>{batch.handover.note}</Line>}
        </dl>
      )}
    </Card>
  );
}

function CountMoney({ batch, onChanged }: { batch: Batch; onChanged: () => void }) {
  const t = useTranslations("admin.delivery");
  const { run, problem, isBusy } = useAction();
  const intentKey = useIntentKey();
  const [cash, setCash] = useState("");
  const [upi, setUpi] = useState("0");
  const [note, setNote] = useState("");
  const cashPaise = parseRupees(cash);
  const upiPaise = parseRupees(upi);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (cashPaise === null || upiPaise === null) return;
    const body = {
      cash_received_paise: cashPaise,
      upi_received_paise: upiPaise,
      note: note.trim() || null,
    };
    await run(
      () =>
        settle(
          api.POST("/api/v1/admin/batches/{batch_id}/reconciliation", {
            params: {
              path: { batch_id: batch.id },
              header: { "Idempotency-Key": intentKey(body) },
            },
            body,
          }),
        ),
      onChanged,
    );
  }

  return (
    <form onSubmit={save} className="flex flex-col gap-3 border-t border-sand pt-3">
      <h3 className="font-semibold">{t("count")}</h3>
      <TextField
        label={t("cashReceived")}
        inputMode="decimal"
        required
        value={cash}
        onChange={(event) => setCash(event.target.value)}
      />
      <TextField
        label={t("upiReceived")}
        inputMode="decimal"
        required
        value={upi}
        onChange={(event) => setUpi(event.target.value)}
      />
      <TextField
        label={t("note")}
        maxLength={500}
        value={note}
        onChange={(event) => setNote(event.target.value)}
      />
      <Notice problem={problem} />
      <button
        type="submit"
        disabled={isBusy || cashPaise === null || upiPaise === null}
        className={outlinePill()}
      >
        {t("save")}
      </button>
    </form>
  );
}
