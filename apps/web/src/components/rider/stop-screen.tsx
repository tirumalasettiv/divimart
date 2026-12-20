"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { Flag } from "@/components/admin/card";
import { LocationPhoto, type TakenPhoto } from "@/components/rider/location-photo";
import { OutcomeFields } from "@/components/rider/outcome-fields";
import { SignaturePad } from "@/components/rider/signature-pad";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { outlinePill, primaryPill, textLink } from "@/components/ui/button-class";
import type { RoundStop } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import type { OutboxEntry } from "@/lib/offline/outbox";
import { emptyDraft, isDraftComplete, outcomeFields } from "@/lib/outcome";

export function StopScreen({
  stop,
  isDone,
  onBack,
  onRecord,
}: {
  stop: RoundStop;
  isDone: boolean;
  onBack: () => void;
  onRecord: (entry: OutboxEntry) => Promise<void>;
}) {
  const t = useTranslations("rider.stop");
  const locale = useLocale();
  const address = [stop.line1, stop.landmark, villageOf(stop, locale), stop.pincode]
    .filter(Boolean)
    .join(", ");
  return (
    <>
      <button type="button" onClick={onBack} className={textLink()}>
        ← {t("back")}
      </button>
      <h1 className="text-2xl font-bold tracking-tight">{stop.recipient_name}</h1>
      <p>{address}</p>
      <p className="text-sm text-muted">{stop.order_number}</p>
      {stop.is_cod_defaulter && <Flag>{t("defaulter")}</Flag>}
      <div className="grid grid-cols-2 gap-3 py-4">
        <a href={`tel:${stop.recipient_mobile}`} className={outlinePill()}>
          {t("call")}
        </a>
        <a
          href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`}
          target="_blank"
          rel="noreferrer"
          className={outlinePill()}
        >
          {t("map")}
        </a>
      </div>
      <p className="rounded-2xl bg-mango px-4 py-3 text-xl font-bold">
        {stop.cod_due_paise
          ? t("collect", { amount: formatPaise(stop.cod_due_paise) })
          : t("prepaid")}
      </p>
      {isDone ? (
        <ul className="py-4">
          {stop.items.map((item) => (
            <li key={item.id}>
              {item.qty} × {nameOf(item, locale)}, {packOf(item, locale)}
            </li>
          ))}
        </ul>
      ) : (
        <OutcomeForm stop={stop} onRecord={onRecord} />
      )}
    </>
  );
}

function OutcomeForm({
  stop,
  onRecord,
}: {
  stop: RoundStop;
  onRecord: (entry: OutboxEntry) => Promise<void>;
}) {
  const t = useTranslations("rider.stop");
  const [draft, setDraft] = useState(() => emptyDraft(stop));
  const [signature, setSignature] = useState<Blob | null>(null);
  const [photo, setPhoto] = useState<TakenPhoto | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const needsSignature = draft.result === "delivered";
  const isReady =
    photo !== null && (!needsSignature || signature !== null) && isDraftComplete(draft, stop);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!photo || (needsSignature && !signature)) return;
    setIsSaving(true);
    const pictures: OutboxEntry["pictures"] = [
      { id: crypto.randomUUID(), kind: "delivery_photo", file: photo.file },
    ];
    if (needsSignature && signature) {
      pictures.push({ id: crypto.randomUUID(), kind: "signature", file: signature });
    }
    const idOf = (kind: OutboxEntry["pictures"][number]["kind"]) =>
      pictures.find((picture) => picture.kind === kind)?.id ?? null;
    await onRecord({
      stopId: stop.id,
      orderNumber: stop.order_number,
      key: crypto.randomUUID(),
      pictures,
      outcome: {
        ...outcomeFields(draft),
        photo_id: idOf("delivery_photo"),
        signature_id: idOf("signature"),
        gps: photo.gps,
        recorded_at: photo.takenAt,
      },
    });
  }

  return (
    <form onSubmit={save} className="flex flex-col gap-5 pt-5 pb-6">
      <OutcomeFields stop={stop} draft={draft} onChange={setDraft} />
      {needsSignature && <SignaturePad onChange={setSignature} />}
      <LocationPhoto onChange={setPhoto} />
      <button type="submit" disabled={!isReady || isSaving} className={primaryPill()}>
        {t("save")}
        <ArrowCircle />
      </button>
    </form>
  );
}
