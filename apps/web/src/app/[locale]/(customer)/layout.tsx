import { getTranslations } from "next-intl/server";
import { CartProvider } from "@/components/cart/cart-provider";
import { AppHeader } from "@/components/layout/app-header";
import { PhoneFrame } from "@/components/layout/phone-frame";
import { pageLocale } from "@/i18n/page-locale";
import { getCurrentSlot, getShopStatus } from "@/lib/api/server";

// The delivery week, prices and stock change while the app is running.
export const dynamic = "force-dynamic";

export default async function CustomerLayout({ children, params }: LayoutProps<"/[locale]">) {
  await pageLocale(params);
  const [slot, status] = await Promise.all([getCurrentSlot(), getShopStatus()]);
  const t = await getTranslations("checkout.page");
  return (
    <PhoneFrame>
      <AppHeader
        slot={slot.ok ? slot.data : undefined}
        isSignedIn
        hasTelugu={!status.ok || status.data.is_telugu_on}
      />
      {status.ok && !status.data.is_online_checkout_on && (
        <p role="status" className="shrink-0 bg-mango-soft px-5 py-2.5 text-sm font-semibold">
          {t("onlineOff")}
        </p>
      )}
      <CartProvider>{children}</CartProvider>
    </PhoneFrame>
  );
}
