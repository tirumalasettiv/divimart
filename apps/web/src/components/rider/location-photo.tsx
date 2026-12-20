"use client";

import { useTranslations } from "next-intl";
import { type ChangeEvent, useEffect, useState } from "react";
import { outlinePill } from "@/components/ui/button-class";
import type { RiderOutcome } from "@/lib/api/types";
import { shrinkPhoto } from "@/lib/offline/picture";

const FIND_WITHIN_MS = 30_000;

export type TakenPhoto = { file: Blob; takenAt: string; gps: RiderOutcome["gps"] };

/** Only a position measured now: an old one could be from the last village. */
function locate(): Promise<RiderOutcome["gps"]> {
  return new Promise((resolve) => {
    if (!("geolocation" in navigator)) return resolve(null);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        resolve({
          lat: coords.latitude.toFixed(6),
          lng: coords.longitude.toFixed(6),
          accuracy_m: Math.round(coords.accuracy),
        }),
      () => resolve(null),
      { enableHighAccuracy: true, maximumAge: 0, timeout: FIND_WITHIN_MS },
    );
  });
}

export function LocationPhoto({ onChange }: { onChange: (photo: TakenPhoto | null) => void }) {
  const t = useTranslations("rider.stop");
  const [preview, setPreview] = useState<string | null>(null);
  const [position, setPosition] = useState<"none" | "locating" | "located" | "missing">("none");

  useEffect(() => () => (preview ? URL.revokeObjectURL(preview) : undefined), [preview]);

  async function take(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    onChange(null);
    setPosition("locating");
    const takenAt = new Date().toISOString();
    const [small, gps] = await Promise.all([shrinkPhoto(file), locate()]);
    setPreview(URL.createObjectURL(small));
    setPosition(gps ? "located" : "missing");
    onChange({ file: small, takenAt, gps });
  }

  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm text-muted">{t("photo")}</span>
      {preview && (
        // A picture that exists only on this phone, so there is nothing to optimise.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={preview}
          alt={t("photo")}
          className="max-h-56 w-full rounded-2xl border border-sand object-cover"
        />
      )}
      <label className={outlinePill("cursor-pointer focus-within:outline-3")}>
        {t(preview ? "retake" : "takePhoto")}
        {/* `capture` opens the camera itself, not the gallery. */}
        <input
          type="file"
          accept="image/*"
          capture="environment"
          onChange={take}
          className="sr-only"
        />
      </label>
      <p role="status" className="text-sm text-muted empty:hidden">
        {position === "locating" && t("locating")}
        {position === "located" && t("located")}
        {position === "missing" && t("noLocation")}
      </p>
    </div>
  );
}
