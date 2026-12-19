"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ConfirmDialog } from "@/components/dialogs";
import { ButtonLink, EmptyState, ErrorState, LINK_CLASS, LoadingRows, PAGE_CLASS, Skeleton, StatePill, TopbarActions, type StateTone } from "@/components/ui";
import { STATUS_LABELS, api, relativeTime, type JobSummary } from "@/lib/api";

const DECISIONS = {
  pending: { label: "Awaiting admin", tone: "pending" },
  approved: { label: "Approved", tone: "auto" },
  rejected: { label: "Rejected", tone: "failed" },
} as const;
const SELECT = "min-h-10 rounded-md border border-border-strong bg-surface px-2 text-sm";

function statusTone(job: JobSummary): StateTone {
  if (job.status === "failed") return "failed";
  if (job.status === "completed") return "auto";
  return job.status === "needs_review" ? "review" : "pending";
}

function BandBar({ job }: { job: JobSummary }) {
  const { auto_fill: auto = 0, needs_review: review = 0, reviewed = 0, blank = 0 } = job.counts;
  const total = auto + review + reviewed + blank;
  if (!total) return <span className="text-sm text-muted">No fields yet</span>;
  const width = (count: number) => `${(count / total) * 100}%`;
  return (
    <div className="w-40">
      <div aria-hidden="true" className="flex h-1.5 overflow-hidden rounded-sm bg-blank-wash">
        <span className="bg-ok" style={{ width: width(auto) }} />
        <span className="bg-accent" style={{ width: width(reviewed) }} />
        <span className="bg-warn" style={{ width: width(review) }} />
      </div>
      <p className="mt-1 text-xs tabular-nums text-muted">
        {auto} auto, {reviewed} confirmed, {review} review, {blank} blank
      </p>
    </div>
  );
}

function Kpi({ label, value }: { label: string; value: number | undefined }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 shadow-card">
      <p className="text-sm text-muted">{label}</p>
      {value === undefined ? <Skeleton className="mt-2 h-7 w-12" /> : <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>}
    </div>
  );
}

export default function HistoryPage() {
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("all");
  const [decision, setDecision] = useState("all");
  const [deleting, setDeleting] = useState<JobSummary | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setJobs((await api<{ jobs: JobSummary[] }>("jobs")).jobs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load history");
    }
  }, []);

  useEffect(() => void load(), [load]);

  const count = (value: JobSummary["status"]) => jobs?.filter((job) => job.status === value).length;
  const shown = useMemo(
    () =>
      jobs?.filter(
        (job) =>
          (status === "all" || job.status === status) &&
          (decision === "all" || (job.status === "completed" && job.review_status === decision)),
      ) ?? [],
    [jobs, status, decision],
  );

  async function confirmDelete() {
    if (!deleting) return;
    setBusy(true);
    try {
      await api(`jobs/${deleting.id}`, { method: "DELETE" });
      setDeleting(null);
      await load();
    } catch (err) {
      setDeleting(null);
      setError(err instanceof Error ? err.message : "Could not delete");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className={PAGE_CLASS}>
      <TopbarActions>
        <ButtonLink href="/upload">New form</ButtonLink>
      </TopbarActions>
      <h1 className="text-3xl text-primary">Form History</h1>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Total" value={jobs?.length} />
        <Kpi label="Completed" value={count("completed")} />
        <Kpi label="Needs review" value={count("needs_review")} />
        <Kpi label="Failed" value={count("failed")} />
      </div>

      <div className="mt-5 flex flex-wrap gap-4">
        <label className="flex items-center gap-2 text-sm">
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value)} className={SELECT}>
            <option value="all">All</option>
            <option value="needs_review">Needs review</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          Decision
          <select value={decision} onChange={(event) => setDecision(event.target.value)} className={SELECT}>
            <option value="all">All</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
        </label>
      </div>

      <div className="mt-4">
        {error && <ErrorState message={error} onRetry={load} />}
        {!jobs && !error && <LoadingRows label="Loading history" />}
        {jobs?.length === 0 && (
          <EmptyState title="No forms yet" action={<ButtonLink href="/upload">Upload your first CV</ButtonLink>}>
            Forms you process will appear here.
          </EmptyState>
        )}
        {jobs && jobs.length > 0 && shown.length === 0 && <EmptyState title="No forms match these filters" />}
        {shown.length > 0 && (
          <div className="overflow-x-auto rounded-lg border border-border bg-surface shadow-card">
            <table className="w-full min-w-[880px] text-left text-sm">
              <thead>
                <tr className="border-b border-border text-muted">
                  {["Form", "Status", "Fields", "Decision", "Updated", "Actions"].map((heading) => (
                    <th key={heading} scope="col" className="px-4 py-2.5 font-medium">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {shown.map((job) => {
                  const done = job.status === "completed";
                  const reviewable = done || job.status === "needs_review";
                  return (
                    <tr key={job.id} className="border-b border-border last:border-b-0">
                      <td className="max-w-64 px-4 py-3">
                        <p className="font-medium break-all">{job.form_name}</p>
                        <p className="text-xs break-all text-muted">From {job.cv_name}</p>
                        {job.error && <p className="mt-1 text-xs text-danger">{job.error}</p>}
                        {job.review_note && <p className="mt-1 text-xs break-words text-muted">Note: {job.review_note}</p>}
                      </td>
                      <td className="px-4 py-3">
                        <StatePill tone={statusTone(job)}>{STATUS_LABELS[job.status]}</StatePill>
                      </td>
                      <td className="px-4 py-3">
                        <BandBar job={job} />
                      </td>
                      <td className="px-4 py-3">
                        {done ? <StatePill tone={DECISIONS[job.review_status].tone}>{DECISIONS[job.review_status].label}</StatePill> : <span className="text-muted">Not submitted</span>}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-muted tabular-nums" title={job.updated_at}>
                        {relativeTime(job.updated_at)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex gap-3 whitespace-nowrap">
                          {job.status !== "failed" && (
                            <Link href={`/upload?job=${job.id}`} className={LINK_CLASS}>
                              {done ? "View" : "Continue"}
                            </Link>
                          )}
                          {reviewable && (
                            <a href={`/api/backend/jobs/${job.id}/pdf?download=1`} className={LINK_CLASS}>
                              Download
                            </a>
                          )}
                          <button onClick={() => setDeleting(job)} className="font-medium text-danger underline underline-offset-4">
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog open={Boolean(deleting)} title="Delete this form?" confirmLabel="Delete form" busy={busy} onConfirm={confirmDelete} onCancel={() => setDeleting(null)}>
        {deleting?.form_name} and its uploaded files will be permanently deleted. This cannot be undone.
      </ConfirmDialog>
    </main>
  );
}
