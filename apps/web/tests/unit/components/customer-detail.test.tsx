import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { CustomerDetail } from "@/components/admin/customer-detail";
import { setAccessToken } from "@/lib/api/session";
import messages from "../../../messages/en.json";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

const server = vi.fn<(request: Request) => Promise<Response>>();
let customer = { is_cod_defaulter: false };

beforeEach(() => {
  customer = { is_cod_defaulter: false };
  setAccessToken("token");
  vi.stubGlobal("fetch", server);
  server.mockImplementation(async (request) => {
    if (request.method === "PATCH") {
      customer = { is_cod_defaulter: true };
      return new Response(null, { status: 204 });
    }
    if (request.url.includes("/orders")) return Response.json({ items: [], next_cursor: null });
    return Response.json({
      id: "c1",
      mobile_masked: "******3210",
      language: "en",
      joined_at: "2026-12-20T03:20:00Z",
      flag_events: [],
      cod_failures: [],
      addresses: [],
      ...customer,
    });
  });
});
afterEach(() => {
  server.mockReset();
  vi.unstubAllGlobals();
});

test("an admin flags a customer, and only with a reason", async () => {
  render(
    <NextIntlClientProvider locale="en" messages={messages} timeZone="Asia/Kolkata">
      <CustomerDetail customerId="c1" />
    </NextIntlClientProvider>,
  );
  const flag = await screen.findByRole("button", { name: "Flag as COD defaulter" });
  expect(flag).toBeDisabled();

  await userEvent.type(screen.getByLabelText("Reason"), "Refused twice");
  await userEvent.click(flag);

  expect(await screen.findByRole("button", { name: "Clear the flag" })).toBeInTheDocument();
  const sent = server.mock.calls.map(([request]) => request).find((r) => r.method === "PATCH");
  expect(await sent?.clone().json()).toEqual({ is_cod_defaulter: true, reason: "Refused twice" });
});
