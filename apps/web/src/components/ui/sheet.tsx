"use client";

import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useRef } from "react";
import { Cross } from "@/components/ui/icons";

/** A panel from the bottom edge. The browser's own dialog traps focus, gives it back, and closes on Esc. */
export function Sheet({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const t = useTranslations("common.action");
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === dialog.current) onClose();
      }}
      className="mx-auto mt-auto mb-0 w-full max-w-[430px] rounded-t-[28px] bg-paper text-ink backdrop:bg-ink/45"
    >
      <div className="flex max-h-[80dvh] flex-col px-5 pt-2.5 pb-5">
        <span className="h-[5px] w-11 shrink-0 self-center rounded-full bg-sand-dark" />
        <div className="flex items-center justify-between gap-3 pt-3 pb-1.5">
          <div className="leading-tight">
            <h2 className="text-xl font-bold tracking-tight">{title}</h2>
            {subtitle && <p className="text-[13px] text-muted">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t("close")}
            className="flex size-11 shrink-0 items-center justify-center rounded-full border-[1.5px] border-sand bg-white"
          >
            <Cross />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
