"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";
import { SheetPage } from "@/components/admin/sheet-page";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import { formatDay, formatPaise } from "@/lib/format";
import { nameOf, packOf, villageOf } from "@/lib/local-text";
import { useLoaded } from "@/lib/use-loaded";

export function PackingSlipsSheet({ slotId }: { slotId: string }) {
  const t = useTranslations("admin.sheet");
  const locale = useLocale();
  const load = useCallback(
    () =>
      settle(
        api.GET("/api/v1/admin/slots/{slot_id}/packing-slips", {
          params: { path: { slot_id: slotId } },
        }),
      ),
    [slotId],
  );
  const { result, reload } = useLoaded(load);
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  const { slips, replacements, delivery_date, is_final } = result.data;
  return (
    <SheetPage title={`${t("slips")} · ${formatDay(delivery_date, locale)}`} isFinal={is_final}>
      {slips.length === 0 && <p className="py-6">{t("empty")}</p>}
      <div className="grid gap-4 pt-4 sm:grid-cols-2 print:grid-cols-2">
        {slips.map(({ order, is_cod_defaulter }) => (
          <article key={order.id} className="break-inside-avoid border border-ink bg-white p-4">
            <header className="flex justify-between gap-3 border-b border-ink pb-2">
              <div>
                <h2 className="text-lg font-bold">{villageOf(order.address, locale)}</h2>
                <p>{order.address.recipient_name}</p>
              </div>
              <p className="text-right text-sm font-semibold">{order.order_number}</p>
            </header>
            <ul className="py-2">
              {order.items
                .filter((item) => item.final_qty > 0)
                .map((item) => (
                  <li key={item.id} className="flex justify-between gap-3 py-0.5">
                    <span>
                      {nameOf(item, locale)}{" "}
                      <span className="text-muted">{packOf(item, locale)}</span>
                    </span>
                    <strong className="tabular-nums">× {item.final_qty}</strong>
                  </li>
                ))}
            </ul>
            <footer className="flex justify-between border-t border-sand-dark pt-2 font-bold">
              <span>
                {order.cod_due_paise
                  ? t("collect", { amount: formatPaise(order.cod_due_paise) })
                  : t("prepaid")}
              </span>
              {is_cod_defaulter && <span>{t("defaulter")}</span>}
            </footer>
          </article>
        ))}
      </div>
      {replacements.length > 0 && (
        <section className="break-inside-avoid pt-6">
          <h2 className="text-lg font-bold">{t("replacements")}</h2>
          <ul className="divide-y divide-sand-dark">
            {replacements.map((item) => (
              <li key={item.complaint.id} className="flex justify-between gap-3 py-2">
                <span>
                  {item.qty} × {nameOf(item.complaint, locale)} {packOf(item, locale)}
                </span>
                <span>
                  {item.recipient_name}, {villageOf(item, locale)} ({item.order_number})
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </SheetPage>
  );
}
