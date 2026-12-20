"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useState } from "react";
import { PagedList } from "@/components/admin/paged-list";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { AdminComplaint } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDay, formatDayTime, formatPaise, parseRupees, rupeesField } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import { useAction } from "@/lib/use-action";
import { useIntentKey } from "@/lib/use-intent-key";

export function ComplaintsScreen() {
  const t = useTranslations("admin.complaints");
  const [isOpen, setIsOpen] = useState(true);
  const [answered, setAnswered] = useState(0);
  const load = useCallback(
    async (cursor?: string) => {
      const page = await settle(
        api.GET("/api/v1/admin/complaints", { params: { query: { is_open: isOpen, cursor } } }),
      );
      if (!page.ok) return page;
      const items = page.data.items.map((item) => ({ ...item, id: item.complaint.id }));
      return { ok: true as const, data: { ...page.data, items } };
    },
    [isOpen],
  );
  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
      <div role="group" aria-label={t("title")} className="flex gap-2 py-4">
        {[true, false].map((value) => (
          <button
            key={String(value)}
            type="button"
            aria-pressed={value === isOpen}
            onClick={() => setIsOpen(value)}
            className={cn(
              "h-11 rounded-full border-[1.5px] border-sand-deep px-5 font-semibold",
              value === isOpen && "border-ink bg-mango",
            )}
          >
            {t(value ? "open" : "closed")}
          </button>
        ))}
      </div>
      <PagedList key={`${isOpen} ${answered}`} load={load} empty={t("empty")} more={t("more")}>
        {(item) => <Complaint item={item} onAnswered={() => setAnswered(answered + 1)} />}
      </PagedList>
    </>
  );
}

function Complaint({ item, onAnswered }: { item: AdminComplaint; onAnswered: () => void }) {
  const t = useTranslations();
  const locale = useLocale();
  const { run, problem } = useAction();
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const { complaint } = item;

  const showPhoto = () =>
    run(
      () =>
        settle(
          api.POST("/api/v1/admin/complaints/{complaint_id}/view-photo", {
            params: { path: { complaint_id: complaint.id } },
          }),
        ),
      ({ url }) => setPhotoUrl(url),
    );

  return (
    <article className="flex flex-col gap-1 px-4 py-4">
      <h2 className="font-bold">
        {nameOf(complaint, locale)} · {t(`orders.problem.reasons.${complaint.reason}`)}
      </h2>
      <p className="text-sm text-muted">
        {item.qty} × {packOf(item, locale)} · {formatPaise(item.line_total_paise)} ·{" "}
        {t(item.is_prepaid ? "admin.complaints.paid" : "admin.complaints.cash")}
      </p>
      <p className="text-sm text-muted">
        {item.recipient_name} · {villageOf(item, locale)} · {item.order_number} ·{" "}
        {formatDayTime(complaint.made_at, locale)}
      </p>
      {complaint.note && <p>“{complaint.note}”</p>}
      <div className="flex gap-5">
        {!photoUrl && (
          <button type="button" onClick={showPhoto} className={textLink()}>
            {t("admin.complaints.photo")}
          </button>
        )}
        <Link href={`/admin/orders/${complaint.order_id}`} className={textLink()}>
          {t("admin.complaints.openOrder")}
        </Link>
      </div>
      {photoUrl && (
        // A private picture behind a link that stops working after five minutes.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={photoUrl}
          alt={nameOf(complaint, locale)}
          className="max-h-96 rounded-xl border border-sand object-contain"
        />
      )}
      <Notice problem={problem} />
      {complaint.status === "open" ? (
        <AnswerForm item={item} onAnswered={onAnswered} />
      ) : (
        <p>
          <strong>
            {t(`orders.problem.status.${complaint.status}`, {
              amount: formatPaise(complaint.refund_paise),
              day: complaint.replacement_date ? formatDay(complaint.replacement_date, locale) : "",
            })}
          </strong>{" "}
          {complaint.answer}
        </p>
      )}
    </article>
  );
}

const DECISIONS = ["refund", "replace", "reject"] as const;

function AnswerForm({ item, onAnswered }: { item: AdminComplaint; onAnswered: () => void }) {
  const t = useTranslations("admin.complaints");
  const intentKey = useIntentKey();
  const { run, problem, isBusy } = useAction();
  const [decision, setDecision] = useState<(typeof DECISIONS)[number]>("refund");
  const [amount, setAmount] = useState(rupeesField(item.line_total_paise));
  const [answer, setAnswer] = useState("");
  const paise = parseRupees(amount);
  const isReady = answer.trim() !== "" && (decision !== "refund" || Boolean(paise));

  async function save(event: FormEvent) {
    event.preventDefault();
    const body = { decision, answer, refund_paise: decision === "refund" ? (paise ?? 0) : 0 };
    await run(
      () =>
        settle(
          api.POST("/api/v1/admin/complaints/{complaint_id}/resolve", {
            params: {
              path: { complaint_id: item.complaint.id },
              header: { "Idempotency-Key": intentKey(body) },
            },
            body,
          }),
        ),
      onAnswered,
    );
  }

  return (
    <form onSubmit={save} className="grid gap-3 pt-2 sm:grid-cols-2">
      <SelectField
        label={t("decision")}
        value={decision}
        onChange={(event) =>
          setDecision(DECISIONS.find((name) => name === event.target.value) ?? "refund")
        }
      >
        {DECISIONS.map((name) => (
          <option key={name} value={name}>
            {t(name)}
          </option>
        ))}
      </SelectField>
      {decision === "refund" && (
        <TextField
          label={t("amount")}
          inputMode="decimal"
          required
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
        />
      )}
      <div className="sm:col-span-2">
        <TextField
          label={t("answer")}
          required
          maxLength={500}
          value={answer}
          onChange={(event) => setAnswer(event.target.value)}
        />
        <Notice problem={problem} />
        <button type="submit" disabled={isBusy || !isReady} className={outlinePill("mt-3")}>
          {t("save")}
        </button>
      </div>
    </form>
  );
}
