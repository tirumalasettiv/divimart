import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { SlotDashboard } from "@/components/admin/slot-dashboard";
import { setAccessToken } from "@/lib/api/session";
import messages from "../../../messages/en.json";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

const server = vi.fn<(request: Request) => Promise<Response>>();

beforeEach(() => {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse("2026-12-20T03:20:00Z"));
  setAccessToken("token");
  vi.stubGlobal("fetch", server);
});
afterEach(() => {
  server.mockReset();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function show() {
  render(
    <NextIntlClientProvider locale="en" messages={messages} timeZone="Asia/Kolkata">
      <SlotDashboard />
    </NextIntlClientProvider>,
  );
}

test("shows this delivery's orders, money and time left", async () => {
  server.mockResolvedValue(
    Response.json({
      slot_id: "s1",
      failed_refund_order_ids: ["o1"],
      cutoff_at: "2026-12-25T11:30:00Z",
      delivery_date: "2026-12-27",
      order_count: 2,
      paid_online_paise: 3000,
      cod_due_paise: 152500,
    }),
  );
  show();

  expect(await screen.findByRole("heading", { name: "Delivery Sun 27 Dec" })).toBeInTheDocument();
  const terms = screen.getAllByRole("term");
  const figures = terms.map((term) => [term.textContent, term.nextElementSibling?.textContent]);
  expect(figures).toEqual([
    ["Orders", "2"],
    ["Orders close", "5d 8h left"],
    ["Paid online", "₹30"],
    ["Cash due", "₹1,525"],
  ]);
  expect(screen.getByRole("alert")).toHaveTextContent("1 refund failed. Please check it.");
  expect(screen.getByRole("link", { name: "Open the order" })).toHaveAttribute(
    "href",
    "/admin/orders/o1",
  );
});

test("a refusal is shown in the API's words, with no made-up figures", async () => {
  const title = "You don't have access to this.";
  server.mockResolvedValue(
    Response.json({ code: "insufficient_role", title, status: 403 }, { status: 403 }),
  );
  show();

  expect(await screen.findByRole("alert")).toHaveTextContent(title);
  expect(screen.queryByRole("definition")).not.toBeInTheDocument();
});
