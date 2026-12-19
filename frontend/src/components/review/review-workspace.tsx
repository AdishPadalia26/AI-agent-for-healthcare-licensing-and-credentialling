"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { Download, MessageSquare, RotateCcw } from "lucide-react";
import { Button, Skeleton, StatePill, TopbarActions, TopbarCrumb } from "@/components/ui";
import { STATUS_LABELS, api, isSensitive, type Band, type JobDetail, type MappedField } from "@/lib/api";
import { cn } from "@/lib/cn";
import ReviewItem from "./review-item";
import SplitPane from "./split-pane";

const PdfWorkspace = dynamic(() => import("./pdf-workspace"), {
  ssr: false,
  loading: () => <Skeleton className="aspect-[17/22] w-full max-w-[900px]" />,
});

type Tab = "review" | "auto" | "blank";
const TABS: { id: Tab; label: string }[] = [
  { id: "review", label: "To confirm" },
  { id: "auto", label: "Auto-filled" },
  { id: "blank", label: "Blank" },
];
const THRESHOLDS = [50, 60, 70, 80];
const DEFAULT_THRESHOLD = 80;
const LEGEND: [string, string][] = [
  ["auto_fill", "Auto-filled"],
  ["needs_review", "Needs review"],
  ["reviewed", "Confirmed"],
  ["blank", "Blank"],
];

function tabOf(field: MappedField): Tab {
  if (field.band === "needs_review" || field.band === "reviewed") return "review";
  return field.band === "auto_fill" ? "auto" : "blank";
}

function groupBySection(fields: MappedField[]) {
  const groups = new Map<string, MappedField[]>();
  for (const field of [...fields].sort((a, b) => a.confidence - b.confidence)) {
    const name = field.section ?? "General";
    groups.set(name, [...(groups.get(name) ?? []), field]);
  }
  return [...groups.entries()];
}

export default function ReviewWorkspace({ job, onChanged, onBack }: { job: JobDetail; onChanged: (job: JobDetail) => void; onBack: () => void }) {
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [accepted, setAccepted] = useState<Set<string>>(new Set());
  const [revealed, setRevealed] = useState<Set<string>>(new Set());
  const [activeId, setActiveId] = useState<string | null>(null);
  const [pendingFocus, setPendingFocus] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("review");
  const [threshold, setThreshold] = useState(DEFAULT_THRESHOLD);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; failed: boolean } | null>(null);
  const [version, setVersion] = useState(0);
  const locked = job.review_status === "approved";

  const editable = useMemo(() => job.fields.filter((f) => f.field_type !== "signature" && f.field_type !== "button"), [job.fields]);
  const lists = useMemo(
    () => ({
      review: editable.filter((f) => tabOf(f) === "review"),
      auto: editable.filter((f) => tabOf(f) === "auto"),
      blank: editable.filter((f) => tabOf(f) === "blank" && f.field_type === "text"),
    }),
    [editable],
  );
  const groups = useMemo(() => groupBySection(lists[tab]), [lists, tab]);
  const order = useMemo(() => groups.flatMap(([, fields]) => fields), [groups]);

  const isConfirmed = useCallback(
    (f: MappedField) => f.band === "reviewed" || accepted.has(f.id) || Boolean(edits[f.id]?.trim()),
    [accepted, edits],
  );
  const bandOf = useCallback((f: MappedField): Band => (isConfirmed(f) ? "reviewed" : f.band), [isConfirmed]);
  const isMasked = useCallback((f: MappedField) => isSensitive(f) && !revealed.has(f.id), [revealed]);
  const valueOf = useCallback((f: MappedField) => edits[f.id] ?? f.value ?? "", [edits]);

  const confirmedCount = lists.review.filter(isConfirmed).length;
  const percent = lists.review.length ? Math.round((confirmedCount / lists.review.length) * 100) : 100;
  const bulkCandidates = lists.review.filter((f) => f.band === "needs_review" && f.confidence >= threshold / 100 && !accepted.has(f.id));
  const unconfirmed = lists.review.length - confirmedCount;

  const focusRow = useCallback((id: string) => {
    const row = document.getElementById(`row-${id}`);
    row?.focus({ preventScroll: true });
    row?.scrollIntoView({ block: "nearest" });
    setActiveId(id);
  }, []);

  const accept = useCallback(
    (field: MappedField) => {
      if (locked) return;
      if (field.band === "needs_review") {
        setAccepted((current) => {
          const next = new Set(current);
          if (next.has(field.id)) next.delete(field.id);
          else next.add(field.id);
          return next;
        });
      }
    },
    [locked],
  );

  const reveal = useCallback((id: string) => {
    setRevealed((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const advance = useCallback(
    (from: string) => {
      const index = order.findIndex((f) => f.id === from);
      const next = order[index + 1];
      if (next) focusRow(next.id);
    },
    [order, focusRow],
  );

  // A box may belong to another tab, so focus waits until that tab has rendered.
  useEffect(() => {
    if (!pendingFocus) return;
    const input = document.getElementById(`review-${pendingFocus}`);
    if (input) {
      input.focus({ preventScroll: true });
      input.scrollIntoView({ block: "center" });
      setPendingFocus(null);
    }
  }, [pendingFocus, tab, groups]);

  function selectFromPdf(field: MappedField) {
    setActiveId(field.id);
    if (!editable.includes(field) || (tabOf(field) === "blank" && field.field_type !== "text")) return;
    setTab(tabOf(field));
    setPendingFocus(field.id);
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement;
      if (event.metaKey || event.ctrlKey || event.altKey || target.closest("input, textarea, select, button, a, dialog")) return;
      const index = order.findIndex((f) => f.id === activeId);
      const key = event.key.toLowerCase();
      if (key === "j" || key === "k") {
        event.preventDefault();
        const next = order[key === "j" ? Math.min(index + 1, order.length - 1) : Math.max(index - 1, 0)];
        if (next) focusRow(next.id);
      } else if (index >= 0 && key === "enter") {
        event.preventDefault();
        accept(order[index]);
        advance(order[index].id);
      } else if (index >= 0 && key === "e") {
        event.preventDefault();
        if (isSensitive(order[index]) && !revealed.has(order[index].id)) reveal(order[index].id);
        const input = document.getElementById(`review-${order[index].id}`) as HTMLInputElement | null;
        input?.focus();
        input?.select();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [order, activeId, accept, advance, focusRow, reveal, revealed]);

  function payload() {
    const confirmed = job.fields
      .filter((f) => f.band === "needs_review" && accepted.has(f.id) && edits[f.id] === undefined)
      .map((f) => ({ id: f.id, value: f.value ?? "" }));
    const edited = Object.entries(edits).map(([id, value]) => ({ id, value }));
    return JSON.stringify({ fields: [...confirmed, ...edited] });
  }

  async function save(finalize: boolean) {
    setBusy(true);
    setMessage(null);
    try {
      const patched = await api<JobDetail>(`jobs/${job.id}/fields`, { method: "PATCH", body: payload() });
      const result = finalize ? await api<JobDetail>(`jobs/${job.id}/finalize`, { method: "POST" }) : patched;
      onChanged(result);
      setEdits({});
      setAccepted(new Set());
      if (finalize) setVersion((v) => v + 1);
      setMessage({ text: finalize ? "Saved. The PDF now includes your confirmed values." : "Progress saved.", failed: false });
    } catch (err) {
      setMessage({ text: err instanceof Error ? err.message : "Could not save", failed: true });
    } finally {
      setBusy(false);
    }
  }

  const pdfPane = (
    <div className="p-4 sm:p-6">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl">Filled Form</h1>
        <ul aria-label="Overlay legend" className="flex flex-wrap gap-3 text-xs text-muted">
          {LEGEND.map(([band, label]) => (
            <li key={band} className="flex items-center gap-1.5">
              <span aria-hidden="true" data-band={band} className="field-box !static inline-block h-3 w-4" />
              {label}
            </li>
          ))}
        </ul>
      </div>
      <PdfWorkspace url={`/api/backend/jobs/${job.id}/pdf?v=${version}`} fields={job.fields} bandOf={bandOf} activeId={activeId} onSelect={selectFromPdf} isMasked={isMasked} previewValue={valueOf} />
    </div>
  );

  const reviewPane = (
    <div className="flex min-h-full flex-col">
      <div className="sticky top-0 z-10 border-b border-border bg-surface p-4">
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="text-lg">Review Details</h2>
          <span className="text-sm tabular-nums text-muted">
            {confirmedCount} of {lists.review.length} confirmed
          </span>
        </div>
        <div role="progressbar" aria-label="Fields confirmed" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} className="mt-2 h-1.5 rounded-sm bg-surface-2">
          <div className="h-1.5 origin-left rounded-sm bg-primary transition-transform duration-200" style={{ transform: `scaleX(${percent / 100})` }} />
        </div>
        <div role="tablist" aria-label="Field groups" className="mt-3 flex gap-1">
          {TABS.map(({ id, label }) => (
            <button
              key={id}
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={cn("min-h-9 rounded-full px-3 text-sm", tab === id ? "bg-primary font-medium text-primary-fg" : "bg-surface-2 text-foreground")}
            >
              {label} <span className="tabular-nums">{lists[id].length}</span>
            </button>
          ))}
        </div>
        {tab === "review" && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
            <Button variant="secondary" disabled={!bulkCandidates.length || locked} onClick={() => setAccepted((current) => new Set([...current, ...bulkCandidates.map((f) => f.id)]))}>
              Accept all at or above
            </Button>
            <label className="sr-only" htmlFor="bulk-threshold">
              Confidence threshold
            </label>
            <select id="bulk-threshold" value={threshold} onChange={(event) => setThreshold(Number(event.target.value))} className="min-h-10 rounded-md border border-border-strong bg-surface px-2 tabular-nums">
              {THRESHOLDS.map((value) => (
                <option key={value} value={value}>
                  {value}%
                </option>
              ))}
            </select>
            <span className="tabular-nums text-muted">{bulkCandidates.length} match</span>
          </div>
        )}
        <p className="mt-2 hidden text-xs text-muted lg:block">Keys: J next, K previous, Enter accept, E edit</p>
      </div>

      <div className="flex-1 space-y-5 p-4">
        {job.review_note && (
          <div className={cn("rounded-md px-3 py-2 text-sm", job.review_status === "rejected" ? "bg-danger-wash text-danger" : "bg-surface-2")}>
            <span className="flex items-center gap-1.5 font-medium">
              <MessageSquare size={14} aria-hidden="true" />
              Admin feedback
            </span>
            <p className="mt-1 break-words">{job.review_note}</p>
          </div>
        )}
        {job.warnings.map((warning) => (
          <p key={warning} className="rounded-md bg-warn-wash px-3 py-2 text-sm text-warn">
            {warning}
          </p>
        ))}
        {order.length === 0 && <p className="text-sm text-muted">No fields in this group.</p>}
        {groups.map(([section, fields]) => (
          <section key={section} aria-label={section}>
            <h3 className="mb-2 text-sm break-words text-muted">{section}</h3>
            <div className="space-y-2">
              {fields.map((field) => (
                <ReviewItem
                  key={field.id}
                  field={field}
                  band={bandOf(field)}
                  value={valueOf(field)}
                  active={field.id === activeId}
                  sensitive={isSensitive(field)}
                  revealed={revealed.has(field.id)}
                  accepted={accepted.has(field.id)}
                  locked={locked}
                  onChange={(value) => setEdits((all) => ({ ...all, [field.id]: value }))}
                  onFocus={() => setActiveId(field.id)}
                  onAccept={() => {
                    accept(field);
                    if ((document.activeElement as HTMLElement | null)?.tagName === "INPUT") advance(field.id);
                  }}
                  onReveal={() => reveal(field.id)}
                  onEscape={() => focusRow(field.id)}
                />
              ))}
            </div>
          </section>
        ))}
      </div>

      <div className="sticky bottom-0 border-t border-border bg-surface p-4">
        <p role="status" className={cn("mb-2 text-sm empty:hidden", message?.failed ? "text-danger" : "text-ok")}>
          {message?.text}
        </p>
        {unconfirmed > 0 && !locked && <p className="mb-2 text-xs text-muted">{unconfirmed} unconfirmed values will stay blank in the PDF.</p>}
        <div className="grid grid-cols-2 gap-2">
          <Button variant="secondary" disabled={busy || locked} onClick={() => save(false)}>
            Save progress
          </Button>
          <Button disabled={busy || locked} onClick={() => save(true)}>
            {locked ? "Approved" : busy ? "Saving..." : "Save & Submit"}
          </Button>
        </div>
      </div>
    </div>
  );

  return (
    <main>
      <TopbarCrumb>/ {job.form_name}</TopbarCrumb>
      <TopbarActions>
        <StatePill tone={job.status === "completed" ? "auto" : "review"}>{STATUS_LABELS[job.status]}</StatePill>
        <Button variant="secondary" aria-label="Back" onClick={onBack} className="px-2.5">
          <RotateCcw size={16} aria-hidden="true" />
        </Button>
        <a
          aria-label="Download PDF"
          href={`/api/backend/jobs/${job.id}/pdf?download=1`}
          className="inline-flex min-h-10 items-center gap-2 rounded-md border border-primary bg-primary px-3 text-sm font-medium text-primary-fg hover:bg-primary-hover"
        >
          <Download size={16} aria-hidden="true" />
          Download
        </a>
      </TopbarActions>
      <SplitPane leftLabel="Filled PDF" rightLabel="Review panel" left={pdfPane} right={reviewPane} />
    </main>
  );
}
