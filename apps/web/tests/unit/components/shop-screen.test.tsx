import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { CartProvider } from "@/components/cart/cart-provider";
import { ShopScreen } from "@/components/shop/shop-screen";
import { setAccessToken } from "@/lib/api/session";
import type { Category, Product } from "@/lib/api/types";
import messages from "../../../messages/en.json";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

const CATEGORIES = [
  { slug: "rice", name_en: "Rice" },
  { slug: "pulses", name_en: "Pulses" },
] as Category[];
const PRODUCTS = [
  {
    slug: "toor-dal",
    category_slug: "pulses",
    name_en: "Toor Dal",
    cod_eligible: true,
    image_id: null,
    variants: [{ id: "dal", pack_label_en: "1 kg", price_paise: 16000, in_stock: true }],
  },
] as Product[];
const SOLD_OUT = "Everything here is sold out this week.";

beforeEach(() => {
  setAccessToken("token");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json({ lines: [] })),
  );
});
afterEach(() => vi.unstubAllGlobals());

async function show() {
  render(
    <NextIntlClientProvider locale="en" messages={messages} timeZone="Asia/Kolkata">
      <CartProvider>
        <ShopScreen categories={CATEGORIES} products={PRODUCTS} deliveryDay="" />
      </CartProvider>
    </NextIntlClientProvider>,
  );
  expect(await screen.findByRole("button", { name: "Add Toor Dal, 1 kg" })).toBeEnabled();
}

test("a category with nothing left says it is sold out", async () => {
  await show();
  expect(screen.queryByText(SOLD_OUT)).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole("button", { name: "Rice" }));

  expect(screen.getByText(SOLD_OUT)).toBeInTheDocument();
});

test("a search with no answer yet does not say sold out", async () => {
  await show();
  await userEvent.click(screen.getByRole("button", { name: "Rice" }));

  await userEvent.type(screen.getByRole("searchbox"), "to");

  expect(screen.queryByText(SOLD_OUT)).not.toBeInTheDocument();
});
