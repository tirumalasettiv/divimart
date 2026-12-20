import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { CartProvider } from "@/components/cart/cart-provider";
import { WeeklyOrderScreen } from "@/components/orders/weekly-order-screen";
import { setAccessToken } from "@/lib/api/session";
import messages from "../../../messages/en.json";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

const CART = {
  lines: [
    {
      variant_id: "dal",
      name_en: "Toor Dal",
      pack_label_en: "1 kg",
      qty: 2,
      unit_price_paise: 16000,
      cod_eligible: true,
    },
  ],
  total_paise: 32000,
  cod_subtotal_paise: 32000,
  online_subtotal_paise: 0,
};
const STANDING = {
  quote: {
    cart: CART,
    options: [
      { pay_all_online: true, online_payable_paise: 32000, cod_payable_paise: 0 },
      { pay_all_online: false, online_payable_paise: 0, cod_payable_paise: 32000 },
    ],
  },
  off_sale: [{ variant_id: "moong", name_en: "Moong Dal", pack_label_en: "1 kg", qty: 1 }],
  address_id: "home",
  pay_all_online: false,
  delivery_date: "2026-12-27",
  places_at: "2126-12-24T11:30:00Z",
  week: "planned",
};
const HOME = {
  id: "home",
  recipient_name: "Lakshmi",
  line1: "1-2",
  area: { village_en: "Repalle" },
};

const server = vi.fn<(request: Request) => Promise<Response>>();
const sent = (method: string) =>
  server.mock.calls.map(([request]) => request).filter((request) => request.method === method);

function answer(standing: object | null) {
  server.mockImplementation(async (request) => {
    const { pathname } = new URL(request.url);
    if (pathname.endsWith("/cart")) return Response.json(CART);
    if (pathname.endsWith("/addresses")) return Response.json([HOME]);
    if (request.method === "DELETE") return new Response(null, { status: 204 });
    return Response.json(standing);
  });
}

beforeEach(() => {
  setAccessToken("token");
  vi.stubGlobal("fetch", server);
});
afterEach(() => {
  server.mockReset();
  vi.unstubAllGlobals();
});

function show() {
  render(
    <NextIntlClientProvider locale="en" messages={messages} timeZone="Asia/Kolkata">
      <CartProvider>
        <WeeklyOrderScreen />
      </CartProvider>
    </NextIntlClientProvider>,
  );
}

test("the cart can become the weekly order", async () => {
  answer(null);
  show();

  await userEvent.click(await screen.findByRole("button", { name: "Use what is in my cart" }));

  await waitFor(() => expect(sent("PUT")).toHaveLength(1));
  expect(await sent("PUT")[0]!.json()).toEqual({
    items: [{ variant_id: "dal", qty: 2 }],
    address_id: "home",
    pay_all_online: true,
  });
});

test("says when it will be ordered, and this week can be skipped", async () => {
  answer(STANDING);
  show();

  expect(await screen.findByText(/Will be ordered on .*5:00 PM/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Skip this week" }));

  await waitFor(() => expect(sent("PUT")).toHaveLength(1));
  expect(sent("PUT")[0]!.url).toMatch(/standing-order\/skip$/);
});

test("once the day has come, the week can no longer be skipped", async () => {
  answer({ ...STANDING, places_at: "2020-12-24T11:30:00Z", week: "placed" });
  show();

  expect(await screen.findByText(/This week's order has been made/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /this week/i })).not.toBeInTheDocument();
});

test("what is off sale for now is shown and stays in the basket", async () => {
  answer(STANDING);
  show();

  expect(await screen.findByText(/not on sale right now/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Toor Dal: quantity"), "3");

  await waitFor(() => expect(sent("PUT")).toHaveLength(1));
  expect(await sent("PUT")[0]!.json()).toMatchObject({
    items: [
      { variant_id: "dal", qty: 3 },
      { variant_id: "moong", qty: 1 },
    ],
  });
});

test("taking out the last item stops the weekly order", async () => {
  answer({ ...STANDING, off_sale: [] });
  show();

  await userEvent.selectOptions(await screen.findByLabelText("Toor Dal: quantity"), "Remove");

  await waitFor(() => expect(sent("DELETE")).toHaveLength(1));
  expect(sent("PUT")).toHaveLength(0);
});
