"use client";

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { Eye, EyeOff } from "lucide-react";
import { Drawer } from "@/components/dialogs";
import { ProvenanceChip } from "@/components/review/review-item";
import { Button, ErrorState, INPUT_CLASS, LoadingRows, Skeleton, StatePill } from "@/components/ui";
import { BAND_LABELS, api, fieldTitle, isSensitive, type AdminJob, type AdminJobDetail, type MappedField } from "@/lib/api";

const PdfWorkspace = dynamic(() => import("@/components/review/pdf-workspace"), {
  ssr: false,
  loading: () => <Skeleton className="aspect-[17/22] w-full" />,
});

function LowConfidenceField({ field }: { field: MappedField }) {
  const [revealed, setRevealed] = useState(false);
  const sensitive = isSensitive(field) && Boolean(field.value);
  return (
    <li className="rounded-md border border-border p-3">
      <div className="flex items-start justify-between gap-2">
        <p className="min-w-0 text-sm font-medium break-words">{fieldTitle(field)}</p>
        <StatePill tone={field.band === "reviewed" ? "reviewed" : "review"}>{BAND_LABELS[field.band]}</StatePill>
      </div>
      <p className="mt-1 flex items-center gap-2 text-sm break-all tabular-nums">
        {sensitive && !revealed ? "••••••••" : field.value || "No value"}
        {sensitive && (
          <button type="button" aria-label={revealed ? "Hide value" : "Reveal value"} aria-pressed={revealed} onClick={() => setRevealed(!revealed)} className="text-muted">
            {revealed ? <EyeOff size={15} aria-hidden="true" /> : <Eye size={15} aria-hidden="true" />}
          </button>
        )}
      </p>
      <ProvenanceChip field={field} />
    </li>
  );
}

export default function AdminDrawer({ job, onClose, onDecided }: { job: AdminJob | null; onClose: () => void; onDecided: () => void }) {
  const [detail, setDetail] = useState<AdminJobDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [decision, setDecision] = useState<"approved" | "rejected" | null>(null);
  const [note, setNote] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const jobId = job?.id;

  useEffect(() => {
    setDetail(null);
    setError(null);
    setDecision(null);
    setNote("");
    setFormError(null);
    if (!jobId) return;
    api<AdminJobDetail>(`admin/jobs/${jobId}`)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load this application"));
  }, [jobId]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!job || !decision) {
      setFormError("Choose approve or reject.");
      return;
    }
    if (decision === "rejected" && !note.trim()) {
      setFormError("A note is required when rejecting.");
      return;
    }
    setBusy(true);
    setFormError(null);
    try {
      await api(`admin/jobs/${job.id}/decision`, { method: "POST", body: JSON.stringify({ decision, note: note.trim() }) });
      onDecided();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save the decision");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Drawer open={Boolean(job)} title={job?.applicant ?? "Application"} onClose={onClose}>
      {job && <p className="mb-4 text-sm break-all text-muted">{job.form_name}</p>}
      {error && <ErrorState message={error} />}
      {!detail && !error && <LoadingRows rows={3} label="Loading application" />}
      {detail && (
        <div className="space-y-6">
          <section aria-label="Filled PDF">
            <PdfWorkspace url={`/api/backend/admin/jobs/${detail.id}/pdf`} fields={detail.low_confidence_fields} isMasked={isSensitive} />
          </section>
          <section>
            <h3 className="text-base">Low-confidence fields</h3>
            {detail.low_confidence_fields.length === 0 ? (
              <p className="mt-2 text-sm text-muted">No low-confidence fields on this application.</p>
            ) : (
              <ul className="mt-2 space-y-2">
                {detail.low_confidence_fields.map((field) => (
                  <LowConfidenceField key={field.id} field={field} />
                ))}
              </ul>
            )}
          </section>
          <form onSubmit={submit} className="border-t border-border pt-4">
            <fieldset>
              <legend className="font-semibold">Decision</legend>
              <div className="mt-2 flex gap-5">
                {[
                  ["approved", "Approve"],
                  ["rejected", "Reject"],
                ].map(([value, label]) => (
                  <label key={value} className="flex min-h-10 items-center gap-2">
                    <input type="radio" name="decision" checked={decision === value} onChange={() => setDecision(value as "approved" | "rejected")} className="size-4 accent-primary" />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            <label htmlFor="decision-note" className="mt-3 block text-sm font-medium">
              Note {decision === "rejected" ? "(required, shared with the applicant)" : "(optional)"}
            </label>
            <textarea id="decision-note" rows={3} value={note} onChange={(event) => setNote(event.target.value)} className={`${INPUT_CLASS} mt-1`} />
            {formError && (
              <p role="alert" className="mt-2 text-sm text-danger">
                {formError}
              </p>
            )}
            <Button type="submit" disabled={busy} className="mt-3">
              {busy ? "Saving..." : "Submit decision"}
            </Button>
          </form>
        </div>
      )}
    </Drawer>
  );
}
