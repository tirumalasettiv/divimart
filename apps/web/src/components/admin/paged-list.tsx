"use client";

import { type ReactNode, useCallback, useState } from "react";
import { outlinePill } from "@/components/ui/button-class";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import type { Problem, Result } from "@/lib/api/result";
import { useLoaded } from "@/lib/use-loaded";

type Page<T> = { items: T[]; next_cursor: string | null };
type Props<T> = {
  /** Must keep its identity between renders. Give the list a new `key` when it changes. */
  load: (cursor?: string) => Promise<Result<Page<T>>>;
  empty: string;
  more: string;
  children: (item: T) => ReactNode;
};

/** A list that loads its first page at once and the next ones on request. */
export function PagedList<T extends { id: string }>(props: Props<T>) {
  const { load } = props;
  const loadFirst = useCallback(() => load(), [load]);
  const { result, reload } = useLoaded(loadFirst);
  if (result === null) return <Loading />;
  if (!result.ok) return <LoadError message={result.problem.title} onRetry={reload} />;
  return <Rows {...props} first={result.data} />;
}

function Rows<T extends { id: string }>({
  first,
  load,
  empty,
  more,
  children,
}: Props<T> & { first: Page<T> }) {
  const [later, setLater] = useState<T[]>([]);
  const [cursor, setCursor] = useState(first.next_cursor);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function showMore(from: string) {
    setIsBusy(true);
    const page = await load(from);
    setIsBusy(false);
    setProblem(page.ok ? null : page.problem);
    if (!page.ok) return;
    setLater((items) => [...items, ...page.data.items]);
    setCursor(page.data.next_cursor);
  }

  if (first.items.length === 0) return <p className="py-6 text-lg font-semibold">{empty}</p>;
  return (
    <>
      <ul className="divide-y divide-sand rounded-2xl border border-sand bg-white">
        {[...first.items, ...later].map((item) => (
          <li key={item.id}>{children(item)}</li>
        ))}
      </ul>
      <Notice problem={problem} />
      {cursor && (
        <button
          type="button"
          disabled={isBusy}
          onClick={() => showMore(cursor)}
          className={outlinePill("mt-4")}
        >
          {more}
        </button>
      )}
    </>
  );
}
