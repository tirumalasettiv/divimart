"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Card, Flag, Line } from "@/components/admin/card";
import { textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { Proof as ProofData } from "@/lib/api/types";
import { formatDayTime } from "@/lib/format";
import { useAction } from "@/lib/use-action";

/** Nothing is fetched until the admin asks, because every look is recorded. */
export function Proof({ orderId }: { orderId: string }) {
  const t = useTranslations("admin.order");
  const { run, problem, isBusy } = useAction();
  const [proof, setProof] = useState<ProofData | null>(null);
  return (
    <Card title={t("proof")}>
      {proof ? (
        <Seen proof={proof} />
      ) : (
        <div className="flex flex-wrap items-center gap-x-3">
          <button
            type="button"
            disabled={isBusy}
            onClick={() =>
              run(
                () =>
                  settle(
                    api.POST("/api/v1/admin/orders/{order_id}/view-proof", {
                      params: { path: { order_id: orderId } },
                    }),
                  ),
                setProof,
              )
            }
            className={textLink()}
          >
            {t("proofOpen")}
          </button>
          <span className="text-sm text-muted">{t("proofHint")}</span>
        </div>
      )}
      <Notice problem={problem} />
    </Card>
  );
}

function Seen({ proof }: { proof: ProofData }) {
  const t = useTranslations("admin.order");
  const locale = useLocale();
  const picture = "max-h-80 w-full rounded-xl border border-sand bg-white object-contain";
  const hasPictures = proof.signature_url || proof.photo_url;
  return (
    <div className="flex flex-col gap-3">
      {proof.needs_review && <Flag>{t("review")}</Flag>}
      {proof.signer_name && <p>{t("signedBy", { name: proof.signer_name })}</p>}
      {proof.is_on_paper && <p>{t("paper")}</p>}
      {/* Private pictures behind links that stop working after five minutes: not for an optimiser. */}
      {proof.signature_url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={proof.signature_url} alt={t("signature")} className={picture} />
      )}
      {proof.photo_url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={proof.photo_url} alt={t("photo")} className={picture} />
      )}
      {!hasPictures && !proof.is_on_paper && <p>{t("deleted")}</p>}
      <dl>
        {proof.rider_name && <Line label={t("rider")}>{proof.rider_name}</Line>}
        <Line label={t("captured")}>{formatDayTime(proof.captured_at, locale)}</Line>
        <Line label={t("received")}>{formatDayTime(proof.received_at, locale)}</Line>
        {proof.distance_m !== null && (
          <Line label={t("distance")}>{t("metres", { metres: proof.distance_m })}</Line>
        )}
      </dl>
      {proof.gps_lat && proof.gps_lng ? (
        <a
          href={`https://www.openstreetmap.org/?mlat=${proof.gps_lat}&mlon=${proof.gps_lng}#map=17/${proof.gps_lat}/${proof.gps_lng}`}
          target="_blank"
          rel="noreferrer"
          className={textLink("self-start")}
        >
          {t("map")}
        </a>
      ) : (
        !proof.is_on_paper && hasPictures && <p>{t("noPosition")}</p>
      )}
    </div>
  );
}
