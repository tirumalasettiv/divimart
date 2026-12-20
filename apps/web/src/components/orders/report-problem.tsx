"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useState } from "react";
import { outlinePill } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { Complaint, Order } from "@/lib/api/types";
import { formatDay, formatPaise } from "@/lib/format";
import { nameOf } from "@/lib/local-text";
import { uploadPicture } from "@/lib/media";
import { shrinkPhoto } from "@/lib/offline/picture";
import { useAction } from "@/lib/use-action";
import { useIntentKey } from "@/lib/use-intent-key";
import { useLoaded } from "@/lib/use-loaded";

const REASONS = ["damaged", "spoiled", "wrong_item", "missing", "other"] as const;

/** For a delivered order. The API decides whether the 24 hours are over. */
export function ReportProblem({ order }: { order: Order }) {
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/orders/{order_id}/complaints", {
          params: { path: { order_id: order.id } },
        }),
      ),
    [order.id],
  );
  const { result, reload } = useLoaded(load);
  if (!result?.ok) return null;
  const reported = new Set(result.data.map((complaint) => complaint.order_item_id));
  const items = order.items.filter((item) => item.final_qty > 0 && !reported.has(item.id));
  return (
    <>
      {result.data.map((complaint) => (
        <Answer key={complaint.id} complaint={complaint} />
      ))}
      {items.length > 0 && <ReportForm items={items} onSent={reload} />}
    </>
  );
}

function Answer({ complaint }: { complaint: Complaint }) {
  const t = useTranslations("orders.problem");
  const locale = useLocale();
  return (
    <div className="border-t border-sand py-4 text-[15px]">
      <p className="font-semibold">
        {nameOf(complaint, locale)} · {t(`reasons.${complaint.reason}`)}
      </p>
      <p>
        {t(`status.${complaint.status}`, {
          amount: formatPaise(complaint.refund_paise),
          day: complaint.replacement_date ? formatDay(complaint.replacement_date, locale) : "",
        })}
      </p>
      {complaint.answer && <p className="text-muted">{complaint.answer}</p>}
    </div>
  );
}

function ReportForm({ items, onSent }: { items: Order["items"]; onSent: () => void }) {
  const t = useTranslations("orders.problem");
  const locale = useLocale();
  const intentKey = useIntentKey();
  const { run, problem, isBusy } = useAction();
  const [isOpen, setIsOpen] = useState(false);
  const [itemId, setItemId] = useState("");
  const [reason, setReason] = useState<(typeof REASONS)[number]>("damaged");
  const [note, setNote] = useState("");
  const [photo, setPhoto] = useState<Blob | null>(null);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!photo) return;
    await run(
      async () => {
        const sent = await uploadPicture("complaint_photo", photo);
        if (!sent.ok) return sent;
        const body = {
          order_item_id: itemId,
          reason,
          note: note.trim() || null,
          photo_id: sent.data,
        };
        return settle(
          api.POST("/api/v1/complaints", {
            body,
            params: { header: { "Idempotency-Key": intentKey(body) } },
          }),
        );
      },
      () => {
        setIsOpen(false);
        setItemId("");
        setNote("");
        setPhoto(null);
        onSent();
      },
    );
  }

  if (!isOpen) {
    return (
      <button type="button" onClick={() => setIsOpen(true)} className={outlinePill("mt-3")}>
        {t("title")}
      </button>
    );
  }
  return (
    <form onSubmit={send} className="flex flex-col gap-4 border-t border-sand py-4">
      <h3 className="text-lg font-bold">{t("title")}</h3>
      <p className="text-sm text-muted">{t("hint")}</p>
      <SelectField
        label={t("item")}
        required
        value={itemId}
        onChange={(event) => setItemId(event.target.value)}
      >
        <option value="" disabled>
          {t("chooseItem")}
        </option>
        {items.map((item) => (
          <option key={item.id} value={item.id}>
            {nameOf(item, locale)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("reason")}
        value={reason}
        onChange={(event) =>
          setReason(REASONS.find((name) => name === event.target.value) ?? "other")
        }
      >
        {REASONS.map((name) => (
          <option key={name} value={name}>
            {t(`reasons.${name}`)}
          </option>
        ))}
      </SelectField>
      <TextField
        label={t("note")}
        maxLength={500}
        value={note}
        onChange={(event) => setNote(event.target.value)}
      />
      <label className={outlinePill("cursor-pointer focus-within:outline-3")}>
        {t(photo ? "photoDone" : "photo")}
        <input
          type="file"
          accept="image/*"
          onChange={async (event) => {
            const file = event.target.files?.[0];
            if (file) setPhoto(await shrinkPhoto(file));
          }}
          className="sr-only"
        />
      </label>
      <Notice problem={problem} />
      <button type="submit" disabled={isBusy || !photo || !itemId} className={outlinePill()}>
        {t("send")}
      </button>
    </form>
  );
}
