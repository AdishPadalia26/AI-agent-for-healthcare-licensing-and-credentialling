"use client";

import { Check, Eye, EyeOff } from "lucide-react";
import { INPUT_CLASS, StatePill } from "@/components/ui";
import { BAND_LABELS, fieldTitle, type Band, type MappedField } from "@/lib/api";
import { cn } from "@/lib/cn";

const BAND_TONES = { auto_fill: "auto", needs_review: "review", reviewed: "reviewed", blank: "blank" } as const;
const MASK = "••••••••";

export function ProvenanceChip({ field }: { field: MappedField }) {
  return (
    <span className="group relative mt-1 block">
      <button type="button" aria-label={`Why this value: ${field.chosen_key ?? "no source"}, ${field.layer}, ${Math.round(field.confidence * 100)}%`} className="flex max-w-full flex-wrap gap-1 text-xs tabular-nums text-muted">
        {[field.chosen_key ?? "no source", field.layer, `${Math.round(field.confidence * 100)}%`].map((tag) => (
          <span key={tag} className="max-w-full truncate rounded-full bg-surface-2 px-2 py-0.5">
            {tag}
          </span>
        ))}
      </button>
      <span role="tooltip" className="absolute top-full left-0 z-10 mt-1 hidden w-full rounded-md border border-border bg-surface p-3 text-xs shadow-float group-focus-within:block group-hover:block">
        <span className="font-medium">Why this value</span>
        <span className="mt-1 block space-y-1 text-muted">
          {field.reasons.length ? field.reasons.map((reason) => <span key={reason} className="block">{reason}</span>) : <span className="block">No additional signals recorded.</span>}
        </span>
      </span>
    </span>
  );
}

export default function ReviewItem({
  field,
  band,
  value,
  active,
  sensitive,
  revealed,
  accepted,
  locked,
  onChange,
  onFocus,
  onAccept,
  onReveal,
  onEscape,
}: {
  field: MappedField;
  band: Band;
  value: string;
  active: boolean;
  sensitive: boolean;
  revealed: boolean;
  accepted: boolean;
  locked: boolean;
  onChange: (value: string) => void;
  onFocus: () => void;
  onAccept: () => void;
  onReveal: () => void;
  onEscape: () => void;
}) {
  const id = `review-${field.id}`;
  const masked = sensitive && !revealed && Boolean(value);

  return (
    <div
      id={`row-${field.id}`}
      tabIndex={-1}
      onClick={onFocus}
      className={cn("field-row rounded-md border p-3 outline-none", active ? "border-primary bg-surface-2" : "border-border bg-surface")}
    >
      <div className="flex items-start justify-between gap-2">
        <label htmlFor={id} className="min-w-0 text-sm font-medium break-words">
          {fieldTitle(field)}
        </label>
        <StatePill tone={BAND_TONES[band]}>{BAND_LABELS[band]}</StatePill>
      </div>
      <div className="mt-1.5 flex gap-2">
        <input
          id={id}
          type="text"
          autoComplete="off"
          value={masked ? MASK : value}
          readOnly={masked || locked}
          onChange={(event) => onChange(event.target.value)}
          onFocus={onFocus}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              onAccept();
            }
            if (event.key === "Escape") onEscape();
          }}
          className={cn(INPUT_CLASS, "tabular-nums")}
        />
        {sensitive && Boolean(value) && (
          <button
            type="button"
            aria-label={revealed ? `Hide ${fieldTitle(field)}` : `Reveal ${fieldTitle(field)}`}
            aria-pressed={revealed}
            onClick={onReveal}
            className="grid size-10 shrink-0 place-items-center rounded-md border border-border-strong hover:bg-surface-2"
          >
            {revealed ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
          </button>
        )}
        {field.band === "needs_review" && (
          <button
            type="button"
            aria-label={`${accepted ? "Accepted" : "Accept"} ${fieldTitle(field)}`}
            aria-pressed={accepted}
            disabled={locked}
            onClick={onAccept}
            className={cn(
              "inline-flex min-h-10 shrink-0 items-center gap-1 rounded-md border px-3 text-sm font-medium disabled:opacity-50",
              accepted ? "border-primary bg-primary text-primary-fg" : "border-border-strong hover:bg-surface-2",
            )}
          >
            <Check size={15} aria-hidden="true" />
            {accepted ? "Accepted" : "Accept"}
          </button>
        )}
      </div>
      {field.chosen_key && <ProvenanceChip field={field} />}
    </div>
  );
}
