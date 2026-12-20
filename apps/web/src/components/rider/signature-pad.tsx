"use client";

import { useTranslations } from "next-intl";
import { type PointerEvent, useEffect, useRef } from "react";
import { textLink } from "@/components/ui/button-class";
import { toBlob } from "@/lib/offline/picture";

const WIDTH = 640;
const HEIGHT = 280;
/** In the pad's own units. A dot or a short dash is not a signature. */
const MIN_INK = 150;

function wipe(canvas: HTMLCanvasElement | null) {
  const pen = canvas?.getContext("2d");
  if (!pen) return;
  pen.fillStyle = "white";
  pen.fillRect(0, 0, WIDTH, HEIGHT);
  pen.lineWidth = 4;
  pen.lineCap = pen.lineJoin = "round";
}

/** Reports the signature when the pen is lifted, and null when there is not enough of one. */
export function SignaturePad({ onChange }: { onChange: (signature: Blob | null) => void }) {
  const t = useTranslations("rider.stop");
  const canvas = useRef<HTMLCanvasElement>(null);
  const last = useRef<{ x: number; y: number } | null>(null);
  const ink = useRef(0);

  useEffect(() => wipe(canvas.current), []);

  function position(event: PointerEvent<HTMLCanvasElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    return {
      x: ((event.clientX - box.left) / box.width) * WIDTH,
      y: ((event.clientY - box.top) / box.height) * HEIGHT,
    };
  }

  function move(event: PointerEvent<HTMLCanvasElement>) {
    const from = last.current;
    const pen = canvas.current?.getContext("2d");
    if (!from || !pen) return;
    const to = position(event);
    pen.beginPath();
    pen.moveTo(from.x, from.y);
    pen.lineTo(to.x, to.y);
    pen.stroke();
    ink.current += Math.hypot(to.x - from.x, to.y - from.y);
    last.current = to;
  }

  async function lift() {
    if (!last.current || !canvas.current) return;
    last.current = null;
    onChange(ink.current >= MIN_INK ? await toBlob(canvas.current, "image/png") : null);
  }

  function clear() {
    wipe(canvas.current);
    ink.current = 0;
    onChange(null);
  }

  return (
    <div>
      <div className="flex items-center justify-between text-sm text-muted">
        <span id="signature-label">{t("sign")}</span>
        <button type="button" onClick={clear} className={textLink()}>
          {t("clear")}
        </button>
      </div>
      <canvas
        ref={canvas}
        width={WIDTH}
        height={HEIGHT}
        role="img"
        aria-labelledby="signature-label"
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId);
          last.current = position(event);
        }}
        onPointerMove={move}
        onPointerUp={lift}
        onPointerCancel={lift}
        className="w-full touch-none rounded-2xl border-[1.5px] border-ink bg-white"
      />
    </div>
  );
}
