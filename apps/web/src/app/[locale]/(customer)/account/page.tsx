import { AccountScreen } from "@/components/account/account-screen";
import { MainNav } from "@/components/layout/main-nav";
import { pageLocale } from "@/i18n/page-locale";

export default async function AccountPage({ params }: PageProps<"/[locale]/account">) {
  await pageLocale(params);
  return (
    <>
      <AccountScreen />
      <MainNav current="account" />
    </>
  );
}
