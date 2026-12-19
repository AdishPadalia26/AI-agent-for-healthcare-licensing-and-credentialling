"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Document, Page } from "react-pdf";
import { ChevronLeft, ChevronRight } from "lucide-react";
import "@/lib/pdf";
import { Skeleton } from "@/components/ui";
import { BAND_LABELS, fieldTitle, type Band, type MappedField } from "@/lib/api";

const MAX_PAGE_WIDTH = 900;
const CHECKED = new Set(["yes", "true", "on", "x", "checked", "1"]);
const NAV_BUTTON = "grid size-9 place-items-center rounded-md border border-border-strong hover:bg-surface-2 disabled:opacity-40";

export default function PdfWorkspace({
  url,
  fields = [],
  bandOf,
  activeId,
  onSelect,
  isMasked,
  previewValue,
}: {
  url: string;
  fields?: MappedField[];
  bandOf?: (field: MappedField) => Band;
  activeId?: string | null;
  onSelect?: (field: MappedField) => void;
  isMasked?: (field: MappedField) => boolean;
  previewValue?: (field: MappedField) => string;
}) {
  const scroller = useRef<HTMLDivElement>(null);
  const sizer = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number>();
  const [pageCount, setPageCount] = useState(0);
  const [page, setPage] = useState(1);
  const [originalWidth, setOriginalWidth] = useState<number>();

  useEffect(() => {
    if (!sizer.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.min(entry.contentRect.width, MAX_PAGE_WIDTH)));
    observer.observe(sizer.current);
    return () => observer.disconnect();
  }, []);

  const active = useMemo(() => fields.find((field) => field.id === activeId), [fields, activeId]);

  useEffect(() => {
    if (active) setPage(active.page + 1);
  }, [active]);

  const scale = width && originalWidth ? width / originalWidth : undefined;
  const visible = scale ? fields.filter((field) => field.page === page - 1) : [];

  useEffect(() => {
    if (!active || !scale || active.page !== page - 1 || !scroller.current) return;
    const pane = scroller.current.closest("section");
    if (pane && pane.scrollHeight > pane.clientHeight) {
      const top = active.bbox[1] * scale + scroller.current.offsetTop;
      pane.scrollTo({ top: Math.max(0, top - pane.clientHeight / 2), behavior: "smooth" });
    }
  }, [active, page, scale]);

  return (
    <div className="flex flex-col items-center">
      <div ref={sizer} className="w-full">
        <div ref={scroller} className="relative mx-auto w-fit max-w-full bg-surface shadow-float">
          <Document
            file={url}
            onLoadSuccess={({ numPages }) => {
              setPageCount(numPages);
              setPage((current) => Math.min(current, numPages));
            }}
            loading={<Skeleton className="aspect-[17/22] w-full min-w-64" />}
            error={<p className="p-8 text-danger">Could not load the PDF.</p>}
          >
            {width && (
              <Page
                pageNumber={page}
                width={width}
                renderTextLayer={false}
                renderAnnotationLayer={false}
                onLoadSuccess={(loaded) => setOriginalWidth(loaded.originalWidth)}
              />
            )}
          </Document>
          {scale &&
            visible.map((field) => {
              const band = bandOf ? bandOf(field) : field.band;
              const [x0, y0, x1, y1] = field.bbox;
              const value = (previewValue ? previewValue(field) : field.value ?? "").trim();
              const masked = Boolean(isMasked?.(field) && value);
              const height = (y1 - y0) * scale;
              // The stored PDF only changes on submit, so confirmed values are drawn here as a live preview.
              const isBox = field.field_type === "checkbox" || field.field_type === "radio";
              const preview =
                band !== "reviewed" || !value ? null : isBox ? (CHECKED.has(value.toLowerCase()) ? "✓" : null) : masked ? "•".repeat(8) : value;
              const description = `${fieldTitle(field)}: ${BAND_LABELS[band]}${masked ? ", masked" : ""}`;
              return (
                <button
                  key={field.id}
                  type="button"
                  tabIndex={-1}
                  aria-label={description}
                  title={description}
                  data-band={band}
                  data-active={field.id === activeId}
                  data-masked={masked}
                  onClick={() => onSelect?.(field)}
                  className="field-box"
                  style={{ left: x0 * scale, top: y0 * scale, width: (x1 - x0) * scale, height }}
                >
                  {preview && (
                    <span className="field-preview" style={{ fontSize: Math.max(7, Math.min(height * 0.62, 13)) }}>
                      {preview}
                    </span>
                  )}
                </button>
              );
            })}
        </div>
      </div>
      <div className="mt-3 flex items-center gap-3">
        <button aria-label="Previous page" disabled={page <= 1} onClick={() => setPage((value) => value - 1)} className={NAV_BUTTON}>
          <ChevronLeft size={18} aria-hidden="true" />
        </button>
        <p className="text-sm tabular-nums" aria-live="polite">
          Page {page} of {pageCount}
        </p>
        <button aria-label="Next page" disabled={page >= pageCount} onClick={() => setPage((value) => value + 1)} className={NAV_BUTTON}>
          <ChevronRight size={18} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
