/** Grey rows in the shape of what is coming. */
export function Loading({ rows = 4 }: { rows?: number }) {
  return (
    <div aria-busy="true" className="flex animate-pulse flex-col gap-3 py-4">
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="h-16 rounded-2xl bg-sand-soft" />
      ))}
    </div>
  );
}
