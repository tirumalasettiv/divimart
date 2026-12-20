import { AppHeader } from "@/components/layout/app-header";
import { PhoneFrame } from "@/components/layout/phone-frame";
import { LoginFlow } from "@/components/login/login-flow";
import { pageLocale } from "@/i18n/page-locale";
import { getShopStatus } from "@/lib/api/server";

// An admin can turn Telugu on or off while the app is running.
export const dynamic = "force-dynamic";

export default async function LoginPage({ params }: PageProps<"/[locale]/login">) {
  await pageLocale(params);
  const status = await getShopStatus();
  return (
    <PhoneFrame>
      <AppHeader isSignedIn={false} hasTelugu={!status.ok || status.data.is_telugu_on} />
      <LoginFlow />
    </PhoneFrame>
  );
}
