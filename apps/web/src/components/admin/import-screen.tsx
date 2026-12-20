"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Flag } from "@/components/admin/card";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { settle } from "@/lib/api/result";
import type { ImportResult } from "@/lib/api/types";
import { formatPaise } from "@/lib/format";
import { useAction } from "@/lib/use-action";

const COLUMNS =
  "sku,category,product,name_en,name_te,pack_en,pack_te,unit,pack_qty,mrp_rupees,price_rupees,stock";

/** Choosing a file only shows what it would do. Nothing is saved until the second button. */
export function ImportScreen() {
  const t = useTranslations("admin.import");
  const { run, problem, isBusy } = useAction();
  const [csv, setCsv] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);

  const send = (text: string, is_dry_run: boolean) =>
    run(
      () => settle(api.POST("/api/v1/admin/products/import", { body: { csv: text, is_dry_run } })),
      setResult,
    );

  return (
    <>
      <Link href="/admin/catalog" className={textLink()}>
        {t("back")}
      </Link>
      <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
      <p className="pt-2 text-muted">{t("hint")}</p>
      <code className="mt-2 block rounded-xl bg-sand-soft p-3 text-sm break-all">{COLUMNS}</code>
      <a
        href={`data:text/csv;charset=utf-8,${encodeURIComponent(`${COLUMNS}\n`)}`}
        download="divimart-price-list.csv"
        className={textLink()}
      >
        {t("template")}
      </a>
      <label className={outlinePill("my-3 cursor-pointer focus-within:outline-3")}>
        {t("file")}
        <input
          type="file"
          accept=".csv,text/csv"
          onChange={async (event) => {
            const input = event.target;
            const text = await input.files?.[0]?.text();
            // Emptied so that choosing the corrected file under the same name is noticed.
            input.value = "";
            if (!text) return;
            setCsv(text);
            void send(text, true);
          }}
          className="sr-only"
        />
      </label>
      <Notice problem={problem} />
      {result && <Outcome result={result} />}
      {result && !result.is_saved && result.errors.length === 0 && result.changes.length > 0 && (
        <button
          type="button"
          disabled={isBusy}
          onClick={() => send(csv, false)}
          className={outlinePill("mt-4")}
        >
          {t("apply")}
        </button>
      )}
    </>
  );
}

function Outcome({ result }: { result: ImportResult }) {
  const t = useTranslations("admin.import");
  if (result.errors.length > 0) {
    return (
      <div role="alert" className="rounded-2xl bg-blush p-4">
        <p className="font-semibold text-brand-dark">{t("errors")}</p>
        <ul className="pt-2">
          {result.errors.map((error) => (
            <li key={`${error.line}${error.problem}`}>
              <strong>{t("line", { line: error.line })}</strong> {error.problem}
            </li>
          ))}
        </ul>
      </div>
    );
  }
  const money = (before: number | null, after: number | null) =>
    after === null
      ? ""
      : [before, after].flatMap((p) => (p === null ? [] : formatPaise(p))).join(" → ");
  return (
    <div role="status">
      <p className="font-semibold">
        {t(result.is_saved ? "saved" : "changes", { count: result.changes.length })}{" "}
        <span className="text-muted">{t("unchanged", { count: result.unchanged_count })}</span>
      </p>
      {result.changes.length > 0 && (
        <div className="mt-2 overflow-x-auto rounded-2xl border border-sand bg-white">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="border-b border-sand text-muted">
              <tr>
                <th className="px-3 py-2">SKU</th>
                <th className="px-3 py-2">{t("price")}</th>
                <th className="px-3 py-2">{t("mrp")}</th>
                <th className="px-3 py-2">{t("stock")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sand">
              {result.changes.map((change) => (
                <tr key={change.sku}>
                  <td className="px-3 py-2 font-semibold">
                    {change.sku} {change.is_new && <Flag>{t("new")}</Flag>}
                  </td>
                  <td className="px-3 py-2">
                    {money(change.price_before_paise, change.price_after_paise)}
                  </td>
                  <td className="px-3 py-2">
                    {money(change.mrp_before_paise, change.mrp_after_paise)}
                  </td>
                  <td className="px-3 py-2">
                    {change.stock_after_qty !== null &&
                      [change.stock_before_qty, change.stock_after_qty]
                        .filter((qty) => qty !== null)
                        .join(" → ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
