import type { ReactNode } from "react";

/** Full width on a phone, a phone-sized column on anything wider. Only its middle part scrolls. */
export function PhoneFrame({ children }: { children: ReactNode }) {
  return (
    <div className="relative mx-auto flex h-dvh max-w-[430px] flex-col overflow-hidden bg-paper">
      {children}
    </div>
  );
}
