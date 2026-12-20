"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";
import { SheetPage } from "@/components/admin/sheet-page";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import { formatDay } from "@/lib/format";
import { nameOf, packOf } from "@/lib/local-text";
import { useLoaded } from "@/lib/use-loaded";

export function PickListSheet({ slotId }: { slotId: string }) {
  const t = useTranslations("admin.sheet");
  const locale = useLocale();
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/admin/slots/{slot_id}/pick-list", {
          params: { path: { slot_id: slotId } },
        }),
      ),
    [slotId],
  );
  const { result, reload } = useLoaded(load);
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  const list = result.data;
  return (
    <SheetPage
      title={`${t("pick")} · ${formatDay(list.delivery_date, locale)}`}
      isFinal={list.is_final}
    >
      {list.lines.length === 0 ? (
        <p className="py-6">{t("empty")}</p>
      ) : (
        <table className="mt-4 w-full text-left">
          <thead className="border-b-2 border-ink">
            <tr>
              <th className="py-2">{t("item")}</th>
              <th className="py-2 text-right">{t("qty")}</th>
              <th className="w-16 py-2 text-right">✓</th>
            </tr>
          </thead>
          <tbody>
            {list.lines.map((line) => (
              <tr key={line.variant_id} className="break-inside-avoid border-b border-sand-dark">
                <td className="py-2.5">
                  <span className="font-semibold">{nameOf(line, locale)}</span>{" "}
                  <span className="text-muted">{packOf(line, locale)}</span>
                </td>
                <td className="py-2.5 text-right text-xl font-bold tabular-nums">{line.qty}</td>
                <td className="py-2.5 text-right">
                  <span className="inline-block size-5 border border-ink" />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </SheetPage>
  );
}
