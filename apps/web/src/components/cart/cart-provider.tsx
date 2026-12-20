"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { api } from "@/lib/api/browser";
import { type Problem, type Result, settle } from "@/lib/api/result";
import type { Cart } from "@/lib/api/types";

/** The API refuses more than this per item. */
export const MAX_QTY = 20;

type Quantities = Record<string, number>;

type CartState = {
  /** Null until the first answer. Every amount shown comes from here, never from sums on the phone. */
  cart: Cart | null;
  quantities: Quantities;
  itemCount: number;
  problem: Problem | null;
  /** True while a change is on its way, when the amounts are about to move. */
  isSaving: boolean;
  setQty: (variantId: string, qty: number) => void;
  reload: () => Promise<void>;
};

const CartContext = createContext<CartState | null>(null);

const quantitiesIn = (cart: Cart): Quantities =>
  Object.fromEntries(cart.lines.map((line) => [line.variant_id, line.qty]));

const getCart = (): Promise<Result<Cart>> => settle(api.GET("/api/v1/cart"));

const putCart = (quantities: Quantities): Promise<Result<Cart>> => {
  const items = Object.entries(quantities).map(([variant_id, qty]) => ({ variant_id, qty }));
  return settle(api.PUT("/api/v1/cart", { body: { items } }));
};

export function CartProvider({ children }: { children: ReactNode }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [quantities, setQuantities] = useState<Quantities>({});
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  // What the customer wants right now. Taps can come faster than renders and replies.
  const wanted = useRef<Quantities>({});
  const saving = useRef(false);

  const accept = useCallback((result: Result<Cart>) => {
    if (result.ok) {
      setCart(result.data);
      wanted.current = quantitiesIn(result.data);
      setQuantities(wanted.current);
    }
    setProblem(result.ok ? null : result.problem);
  }, []);

  const reload = useCallback(async () => accept(await getCart()), [accept]);

  useEffect(() => {
    let isCurrent = true;
    void getCart().then((result) => {
      if (isCurrent) accept(result);
    });
    return () => {
      isCurrent = false;
    };
  }, [accept]);

  const setQty = useCallback(
    (variantId: string, qty: number) => {
      const next = { ...wanted.current };
      if (qty <= 0) delete next[variantId];
      else next[variantId] = Math.min(qty, MAX_QTY);
      wanted.current = next;
      setQuantities(next);
      if (saving.current) return;

      // One save at a time, always of the newest wish, so an older one can never land last.
      const save = async () => {
        saving.current = true;
        setIsSaving(true);
        let sent: Quantities;
        let result: Result<Cart>;
        do {
          sent = wanted.current;
          result = await putCart(sent);
        } while (result.ok && sent !== wanted.current);
        saving.current = false;
        setIsSaving(false);
        accept(result);
        if (!result.ok) {
          // Show what the server really has, and keep saying why the change failed.
          const actual = await getCart();
          if (actual.ok) accept(actual);
          setProblem(result.problem);
        }
      };
      void save();
    },
    [accept],
  );

  const value = useMemo(
    () => ({
      cart,
      quantities,
      itemCount: Object.values(quantities).reduce((sum, qty) => sum + qty, 0),
      problem,
      isSaving,
      setQty,
      reload,
    }),
    [cart, quantities, problem, isSaving, setQty, reload],
  );
  return <CartContext value={value}>{children}</CartContext>;
}

export function useCart(): CartState {
  const state = useContext(CartContext);
  if (!state) throw new Error("useCart needs a CartProvider above it");
  return state;
}
