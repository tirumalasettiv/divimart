"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { Product } from "@/lib/api/types";

const MIN_LENGTH = 2;
const WAIT_MS = 250;

/** Asks the API, which also knows the Telugu names, the local names and common typos. */
export function useSearch() {
  const [typed, setTyped] = useState("");
  const [found, setFound] = useState<{ q: string; result: Result<Product[]> } | null>(null);
  const q = typed.trim();
  const isSearching = q.length >= MIN_LENGTH;

  useEffect(() => {
    if (!isSearching) return;
    let isCurrent = true;
    const timer = setTimeout(async () => {
      const page = await settle(
        api.GET("/api/v1/catalog/products", { params: { query: { q, limit: 100 } } }),
      );
      if (!isCurrent) return;
      setFound({ q, result: page.ok ? { ok: true, data: page.data.items } : page });
    }, WAIT_MS);
    return () => {
      isCurrent = false;
      clearTimeout(timer);
    };
  }, [q, isSearching]);

  return {
    typed,
    setTyped,
    q,
    isSearching,
    // While the next answer is on its way, the last one stays on the screen.
    result: isSearching ? (found?.result ?? null) : null,
  };
}
