"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { usePathname, useRouter } from "@/i18n/navigation";

/**
 * Filters that the address bar follows, so coming back to a list finds it as it was. They are kept
 * here too: the address bar lags behind, and a quick second change would undo the first.
 */
export function useQueryFilters<Name extends string>() {
  const atOpening = useSearchParams().toString();
  const [query, setQuery] = useState(atOpening);
  const pathname = usePathname();
  const router = useRouter();

  function change(name: Name, value: string) {
    const next = new URLSearchParams(query);
    if (value) next.set(name, value);
    else next.delete(name);
    setQuery(next.toString());
    router.replace(next.size ? `${pathname}?${next}` : pathname);
  }

  return { query, filters: new URLSearchParams(query), change };
}
