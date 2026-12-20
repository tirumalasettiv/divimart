import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { OrdersBook } from "@/components/admin/orders-book";
import { setAccessToken } from "@/lib/api/session";
import messages from "../../../messages/en.json";

const { replace, search } = vi.hoisted(() => ({ replace: vi.fn(), search: { text: "" } }));
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(search.text) }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
  usePathname: () => "/admin/orders",
  useRouter: () => ({ replace }),
}));

const ROW = {
  id: "o1",
  order_number: "DM-2612-00042",
  status: "confirmed",
  payment_state: "cod_due",
  placed_at: "2026-12-20T03:20:00Z",
  delivery_date: "2026-12-27",
  recipient_name: "Lakshmi",
  customer_mobile_masked: "******3210",
  village_en: "Repalle",
  village_te: "రేపల్లె",
  total_paise: 35000,
  cod_due_paise: 32000,
};
const server = vi.fn<(request: Request) => Promise<Response>>();

beforeEach(() => {
  search.text = "";
  setAccessToken("token");
  vi.stubGlobal("fetch", server);
  server.mockImplementation(async ({ url }) =>
    url.includes("/filters")
      ? Response.json({ slots: [{ id: "s1", delivery_date: "2026-12-27" }], areas: [] })
      : Response.json({ items: [ROW], next_cursor: null }),
  );
});
afterEach(() => {
  replace.mockReset();
  server.mockReset();
  vi.unstubAllGlobals();
});

function show() {
  render(
    <NextIntlClientProvider locale="en" messages={messages} timeZone="Asia/Kolkata">
      <OrdersBook />
    </NextIntlClientProvider>,
  );
}

test("lists orders with the number masked and the cash to collect", async () => {
  show();

  const row = await screen.findByRole("link");
  expect(row).toHaveAttribute("href", "/admin/orders/o1");
  for (const text of ["Lakshmi · Repalle", "******3210", "₹350", "Cash due", "₹320 in cash"]) {
    expect(row).toHaveTextContent(text);
  }
});

test("the filters in the address bar are the ones asked for", async () => {
  search.text = "payment_state=cod_due&mobile_last4=3210";
  show();

  await screen.findByRole("link");
  const asked = server.mock.calls.map(([request]) => new URL(request.url));
  const book = asked.find((url) => url.pathname.endsWith("/admin/orders"));
  expect(book?.search).toBe("?payment_state=cod_due&mobile_last4=3210");
});

test("a number is looked up only once all four digits are typed", async () => {
  show();
  const field = await screen.findByLabelText("Last 4 digits of the mobile number");

  await userEvent.type(field, "321");
  expect(replace).not.toHaveBeenCalled();
  await userEvent.type(field, "0");
  expect(replace).toHaveBeenCalledExactlyOnceWith("/admin/orders?mobile_last4=3210");
});
