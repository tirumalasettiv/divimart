"use client";

import { useState } from "react";
import { cn } from "@/lib/cn";

const LENGTH = 6;

/** One real input drawn as six boxes, so pasting and the phone's "fill in code" button both work. */
export function CodeBoxes({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const [hasFocus, setHasFocus] = useState(false);
  return (
    <div className="relative">
      <div aria-hidden="true" className="grid grid-cols-6 gap-2.5">
        {Array.from({ length: LENGTH }, (_, box) => (
          <span
            key={box}
            className={cn(
              "flex h-15 items-center justify-center border-b-2 border-sand-dark text-[28px] font-medium",
              box < value.length && "border-ink",
              hasFocus && box === Math.min(value.length, LENGTH - 1) && "border-brand bg-cream",
            )}
          >
            {value[box]}
          </span>
        ))}
      </div>
      <input
        aria-label={label}
        type="text"
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={LENGTH}
        value={value}
        onChange={(event) => onChange(event.target.value.replace(/\D/g, "").slice(0, LENGTH))}
        onFocus={() => setHasFocus(true)}
        onBlur={() => setHasFocus(false)}
        className="absolute inset-0 size-full opacity-0"
      />
    </div>
  );
}
