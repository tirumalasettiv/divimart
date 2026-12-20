import { AddressScreen } from "@/components/checkout/address-screen";
import { pageLocale } from "@/i18n/page-locale";

export default async function AddressPage({
  params,
  searchParams,
}: PageProps<"/[locale]/checkout/address">) {
  await pageLocale(params);
  const { id } = await searchParams;
  return <AddressScreen addressId={typeof id === "string" ? id : undefined} />;
}
