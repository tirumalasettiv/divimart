import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Packing } from "@/components/admin/packing";
import { setAccessToken } from "@/lib/api/session";
import type { AdminOrder } from "@/lib/api/types";
import messages from "../../../messages/en.json";

const DETAIL = {
  order: {
    id: "o1",
    items: [
      { id: "i1", name_en: "Toor Dal", final_qty: 3, substitution_pref: "replace_similar" },
      { id: "i2", name_en: "Tomato", final_qty: 1, substitution_pref: "refund" },
    ],
  },
} as AdminOrder;
const pack = (variant_id: string, name_en: string, available_qty: number) => ({
  variant_id,
  name_en,
  pack_label_en: "1 kg",
  price_paise: 13000,
  available_qty,
});

const server = vi.fn<(request: Request) => Promise<Response>>();
beforeEach(() => {
  setAccessToken("token");
  vi.stubGlobal("fetch", server);
  server.mockImplementation(async ({ method }) =>
    method === "GET"
      ? Response.json([pack("moong", "Moong Dal", 5), pack("urad", "Urad Dal", 2)])
      : new Response(null, { status: 204 }),
  );
});
afterEach(() => {
  server.mockReset();
  vi.unstubAllGlobals();
});

async function markShort(name: string, packed: string) {
  render(
    <NextIntlClientProvider locale="en" messages={messages}>
      <Packing detail={DETAIL} onChanged={vi.fn()} />
    </NextIntlClientProvider>,
  );
  await userEvent.click(screen.getByRole("button", { name: "Mark short" }));
  await userEvent.selectOptions(screen.getByLabelText(`${name}: packed`), packed);
}
const save = () => screen.getByRole("button", { name: "Save short items" });

test("nothing is refunded by accident while a replacement is wanted but not chosen", async () => {
  await markShort("Toor Dal", "0");
  expect(save()).toBeDisabled();

  const instead = screen.getByLabelText("Send in place of Toor Dal");
  await waitFor(() => expect(instead).toBeEnabled());
  // Three are missing, and only two of these are left.
  expect(screen.getByRole("option", { name: /Urad Dal.*2 in stock/ })).toBeDisabled();
  await userEvent.selectOptions(instead, "moong");
  await userEvent.click(save());

  const post = server.mock.calls.map(([request]) => request).find((r) => r.method === "POST")!;
  expect(await post.json()).toEqual({
    items: [{ item_id: "i1", packed_qty: 0, substitute_variant_id: "moong" }],
  });
});

test("a customer who wants a refund needs no choice", async () => {
  await markShort("Tomato", "0");

  expect(screen.getByText("The customer wants a refund for this item.")).toBeInTheDocument();
  expect(save()).toBeEnabled();
});
