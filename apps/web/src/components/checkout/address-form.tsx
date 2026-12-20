"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import { parseMobile } from "@/components/login/send-code";
import { ArrowCircle } from "@/components/ui/arrow-circle";
import { outlinePill, primaryPill } from "@/components/ui/button-class";
import { Notice } from "@/components/ui/notice";
import { TextField } from "@/components/ui/text-field";
import { useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Problem, settle } from "@/lib/api/result";
import type { Address, ServiceArea } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { villageOf } from "@/lib/local-text";

export function AddressForm({ address, mobile }: { address: Address | null; mobile: string }) {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const [fields, setFields] = useState({
    pincode: address?.area.pincode ?? "",
    name: address?.recipient_name ?? "",
    mobile: (address?.recipient_mobile ?? mobile).replace("+91", ""),
    line1: address?.line1 ?? "",
    landmark: address?.landmark ?? "",
  });
  const [areas, setAreas] = useState<ServiceArea[]>(address ? [address.area] : []);
  const [areaId, setAreaId] = useState(address?.area.id ?? "");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [hasJoined, setHasJoined] = useState(false);
  const [isBusy, setIsBusy] = useState(false);

  const set = (name: keyof typeof fields) => (event: { target: { value: string } }) =>
    setFields((current) => ({ ...current, [name]: event.target.value }));

  async function changePincode(typed: string) {
    const pincode = typed.replace(/\D/g, "").slice(0, 6);
    setFields((current) => ({ ...current, pincode }));
    setAreas([]);
    setAreaId("");
    setProblem(null);
    setHasJoined(false);
    if (pincode.length < 6) return;
    const served = await settle(api.GET("/api/v1/zones/check", { params: { query: { pincode } } }));
    if (!served.ok) {
      setProblem(served.problem);
      return;
    }
    setAreas(served.data.areas);
    setAreaId(served.data.areas[0]?.id ?? "");
  }

  async function joinWaitlist() {
    const joined = await settle(
      api.POST("/api/v1/zones/waitlist", { body: { mobile, pincode: fields.pincode } }),
    );
    if (joined.ok) setHasJoined(true);
    setProblem(joined.ok ? null : joined.problem);
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    const recipientMobile = parseMobile(fields.mobile);
    if (!recipientMobile) {
      setProblem({ code: "invalid_mobile", title: t("login.mobile.invalid"), status: 0 });
      return;
    }
    setIsBusy(true);
    const body = {
      service_area_id: areaId,
      recipient_name: fields.name,
      recipient_mobile: recipientMobile,
      line1: fields.line1,
      landmark: fields.landmark || null,
    };
    const saved = await settle(
      address
        ? api.PUT("/api/v1/me/addresses/{address_id}", {
            params: { path: { address_id: address.id } },
            body,
          })
        : api.POST("/api/v1/me/addresses", { body }),
    );
    if (saved.ok) {
      router.replace("/checkout");
      return;
    }
    setIsBusy(false);
    setProblem(saved.problem);
  }

  return (
    <form onSubmit={save} className="flex flex-1 flex-col gap-5">
      <TextField
        label={t("checkout.address.pincode")}
        inputMode="numeric"
        autoComplete="postal-code"
        required
        value={fields.pincode}
        onChange={(event) => changePincode(event.target.value)}
      />
      <Notice problem={problem} />
      {problem?.code === "area_not_served" && (
        <button type="button" onClick={joinWaitlist} className={outlinePill()}>
          {t("checkout.address.joinWaitlist")}
        </button>
      )}
      {hasJoined && (
        <p role="status" className="rounded-2xl bg-leaf-soft px-4 py-3 text-sm text-leaf">
          {t("checkout.address.joined")}
        </p>
      )}
      {areas.length > 0 && (
        <fieldset>
          <legend className="pb-2 text-sm text-muted">{t("checkout.address.village")}</legend>
          <div className="flex flex-wrap gap-2">
            {areas.map((area) => (
              <label
                key={area.id}
                className={cn(
                  "flex h-11 cursor-pointer items-center gap-2 rounded-full border-[1.5px] border-sand bg-white px-4 text-[15px] font-semibold",
                  area.id === areaId && "border-brand text-brand",
                )}
              >
                <input
                  type="radio"
                  name="area"
                  checked={area.id === areaId}
                  onChange={() => setAreaId(area.id)}
                  className="accent-brand"
                />
                {villageOf(area, locale)}
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <TextField
        label={t("checkout.address.line1")}
        autoComplete="street-address"
        required
        maxLength={200}
        value={fields.line1}
        onChange={set("line1")}
      />
      <TextField
        label={t("checkout.address.landmark")}
        maxLength={200}
        value={fields.landmark}
        onChange={set("landmark")}
      />
      <TextField
        label={t("checkout.address.name")}
        autoComplete="name"
        required
        maxLength={80}
        value={fields.name}
        onChange={set("name")}
      />
      <TextField
        label={t("checkout.address.mobile")}
        prefix="+91"
        type="tel"
        inputMode="numeric"
        autoComplete="tel-national"
        required
        value={fields.mobile}
        onChange={set("mobile")}
      />
      <button type="submit" disabled={isBusy || !areaId} className={primaryPill("mt-auto")}>
        {t("checkout.address.save")}
        <ArrowCircle />
      </button>
    </form>
  );
}
