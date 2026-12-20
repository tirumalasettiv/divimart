"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { Batch } from "@/lib/api/types";
import { uploadPicture } from "@/lib/media";
import { shrinkPhoto } from "@/lib/offline/picture";
import { useAction } from "@/lib/use-action";

/** The signed paper sheet of a round. Nothing is fetched until the admin asks: looks are recorded. */
export function ManifestPhotos({ batch, onChanged }: { batch: Batch; onChanged: () => void }) {
  const t = useTranslations("admin.delivery");
  const { run, problem, isBusy } = useAction();
  const [links, setLinks] = useState<string[]>([]);
  const path = { params: { path: { batch_id: batch.id } } };

  const add = (file: File) =>
    run(
      async () => {
        const sent = await uploadPicture("manifest_photo", await shrinkPhoto(file));
        if (!sent.ok) return sent;
        return settle(
          api.POST("/api/v1/admin/batches/{batch_id}/manifest-photos", {
            ...path,
            body: { photo_id: sent.data },
          }),
        );
      },
      () => {
        setLinks([]);
        onChanged();
      },
    );

  const show = () =>
    run(
      () => settle(api.POST("/api/v1/admin/batches/{batch_id}/view-manifest-photos", path)),
      (photos) => setLinks(photos.map(({ url }) => url)),
    );

  return (
    <div className="flex flex-col gap-2 border-t border-sand py-3">
      {batch.manifest_photo_count > 0 && links.length === 0 && (
        <button type="button" disabled={isBusy} onClick={show} className={textLink("self-start")}>
          {t("sheetShow", { count: batch.manifest_photo_count })}
        </button>
      )}
      {links.map((link, index) => (
        // Private pictures behind links that stop working after five minutes: not for an optimiser.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          key={link}
          src={link}
          alt={t("sheetPhoto", { number: index + 1 })}
          className="w-full rounded-xl border border-sand bg-white object-contain"
        />
      ))}
      <label className={outlinePill("cursor-pointer focus-within:outline-3")}>
        {t("sheetAdd")}
        <input
          type="file"
          accept="image/*"
          disabled={isBusy}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void add(file);
            event.target.value = "";
          }}
          className="sr-only"
        />
      </label>
      <Notice problem={problem} />
    </div>
  );
}
