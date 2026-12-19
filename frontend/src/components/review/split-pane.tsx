"use client";

import { useRef, useState, type CSSProperties, type KeyboardEvent, type ReactNode } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/cn";

const MIN = 25;
const MAX = 80;
const clamp = (value: number) => Math.min(MAX, Math.max(MIN, value));
const TOGGLE = "grid size-7 place-items-center rounded-sm border border-border bg-surface text-muted hover:text-foreground";

export default function SplitPane({ left, right, leftLabel, rightLabel }: { left: ReactNode; right: ReactNode; leftLabel: string; rightLabel: string }) {
  const container = useRef<HTMLDivElement>(null);
  const [split, setSplit] = useState(60);
  const [hidden, setHidden] = useState<"left" | "right" | null>(null);

  function drag(event: React.PointerEvent<HTMLDivElement>) {
    const rect = container.current?.getBoundingClientRect();
    if (rect && event.currentTarget.hasPointerCapture(event.pointerId)) {
      setSplit(clamp(((event.clientX - rect.left) / rect.width) * 100));
    }
  }

  function onKey(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "ArrowLeft") setSplit((value) => clamp(value - 3));
    if (event.key === "ArrowRight") setSplit((value) => clamp(value + 3));
  }

  const style = { "--split": `${split}%` } as CSSProperties;

  return (
    <div ref={container} style={style} className="flex flex-col lg:h-[calc(100vh-8rem)] lg:flex-row">
      <section
        aria-label={leftLabel}
        className={cn("min-w-0 lg:overflow-y-auto", hidden === "left" ? "lg:hidden" : hidden === "right" ? "lg:flex-1" : "lg:w-[var(--split)]")}
      >
        {left}
      </section>

      <div className="relative hidden shrink-0 lg:flex lg:w-9 lg:flex-col lg:items-center lg:gap-1 lg:border-x lg:border-border lg:bg-surface lg:py-2">
        <button aria-label={hidden === "left" ? `Show ${leftLabel}` : `Hide ${leftLabel}`} disabled={hidden === "right"} onClick={() => setHidden(hidden === "left" ? null : "left")} className={TOGGLE}>
          {hidden === "left" ? <ChevronRight size={15} aria-hidden="true" /> : <ChevronLeft size={15} aria-hidden="true" />}
        </button>
        <button aria-label={hidden === "right" ? `Show ${rightLabel}` : `Hide ${rightLabel}`} disabled={hidden === "left"} onClick={() => setHidden(hidden === "right" ? null : "right")} className={TOGGLE}>
          {hidden === "right" ? <ChevronLeft size={15} aria-hidden="true" /> : <ChevronRight size={15} aria-hidden="true" />}
        </button>
        {!hidden && (
          <div
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize panels"
            aria-valuenow={Math.round(split)}
            aria-valuemin={MIN}
            aria-valuemax={MAX}
            tabIndex={0}
            onKeyDown={onKey}
            onPointerDown={(event) => event.currentTarget.setPointerCapture(event.pointerId)}
            onPointerMove={drag}
            className="mt-1 w-2 flex-1 cursor-col-resize touch-none rounded-sm hover:bg-surface-2"
          />
        )}
      </div>

      <section aria-label={rightLabel} className={cn("min-w-0 lg:flex-1 lg:overflow-y-auto", hidden === "right" && "lg:hidden")}>
        {right}
      </section>
    </div>
  );
}
