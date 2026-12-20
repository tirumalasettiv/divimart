import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { CartProvider, MAX_QTY, useCart } from "@/components/cart/cart-provider";

const { GET, PUT } = vi.hoisted(() => ({ GET: vi.fn(), PUT: vi.fn() }));
vi.mock("@/lib/api/browser", () => ({ api: { GET, PUT } }));

type Sent = { body: { items: { variant_id: string; qty: number }[] } };
const reply = (items: Sent["body"]["items"]) => ({
  data: { lines: items, subtotal_paise: items.reduce((sum, item) => sum + item.qty * 100, 0) },
  response: new Response(null, { status: 200 }),
});

beforeEach(() => {
  GET.mockReset().mockResolvedValue(reply([]));
  PUT.mockReset().mockImplementation((_path: string, sent: Sent) =>
    Promise.resolve(reply(sent.body.items)),
  );
});

async function openCart() {
  const view = renderHook(useCart, { wrapper: CartProvider });
  await waitFor(() => expect(view.result.current.cart).not.toBeNull());
  return view.result;
}

test("quick taps all count, and the last one wins", async () => {
  const cart = await openCart();

  act(() => {
    for (const qty of [1, 2, 3, 4]) cart.current.setQty("rice", qty);
  });

  expect(cart.current.itemCount).toBe(4);
  await waitFor(() => expect(cart.current.isSaving).toBe(false));
  expect(cart.current.cart?.subtotal_paise).toBe(400);
  // The first tap goes out alone and the rest together, never one request per tap.
  expect(PUT).toHaveBeenCalledTimes(2);
});

test("zero removes the item and the limit holds", async () => {
  const cart = await openCart();

  act(() => cart.current.setQty("rice", MAX_QTY + 5));
  await waitFor(() => expect(cart.current.isSaving).toBe(false));
  expect(cart.current.quantities).toEqual({ rice: MAX_QTY });

  act(() => cart.current.setQty("rice", 0));
  await waitFor(() => expect(cart.current.isSaving).toBe(false));
  expect(cart.current.quantities).toEqual({});
});

test("a refused change goes back to what the server has, and says why", async () => {
  const cart = await openCart();
  PUT.mockResolvedValue({
    error: { code: "any", title: "Not today." },
    response: new Response(null, { status: 409 }),
  });

  act(() => cart.current.setQty("rice", 2));

  await waitFor(() => expect(cart.current.problem?.title).toBe("Not today."));
  expect(cart.current.itemCount).toBe(0);
});
