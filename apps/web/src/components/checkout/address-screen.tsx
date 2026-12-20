"use client";

import { useTranslations } from "next-intl";
import { useCallback } from "react";
import { AddressForm } from "@/components/checkout/address-form";
import { PageTitle } from "@/components/layout/page-title";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { Address } from "@/lib/api/types";
import { useLoaded } from "@/lib/use-loaded";

type Start = { address: Address | null; mobile: string };

async function loadAddress(addressId?: string): Promise<Result<Start>> {
  const [me, addresses] = await Promise.all([
    settle(api.GET("/api/v1/me")),
    settle(api.GET("/api/v1/me/addresses")),
  ]);
  if (!me.ok) return me;
  if (!addresses.ok) return addresses;
  const address = addresses.data.find(({ id }) => id === addressId) ?? null;
  return { ok: true, data: { address, mobile: me.data.mobile } };
}

/** Changes the address with this id, or adds a new one. */
export function AddressScreen({ addressId }: { addressId?: string }) {
  const t = useTranslations("checkout.address");
  const load = useCallback(() => loadAddress(addressId), [addressId]);
  const { result, reload } = useLoaded(load);
  return (
    <>
      <PageTitle title={t("title")} subtitle={t("subtitle")} backTo="/checkout" />
      <main className="flex flex-1 scroll-quiet flex-col px-5 pt-4 pb-5">
        {result === null && <Loading />}
        {result && !result.ok && <LoadError message={result.problem.title} onRetry={reload} />}
        {result?.ok && <AddressForm {...result.data} />}
      </main>
    </>
  );
}
