"use client";

import { Check, XCircle } from "lucide-react";
import { ButtonLink, ErrorState, StatePill } from "@/components/ui";
import { BAND_LABELS, type Band, type JobSummary } from "@/lib/api";
import { cn } from "@/lib/cn";

const STEPS = ["Uploaded", "OCR", "Mapping fields", "Filling PDF", "Ready for review"];
const STEP_INDEX: Partial<Record<JobSummary["status"], number>> = { queued: 1, extracting: 1, mapping: 2, filling: 3, needs_review: 4, completed: 4 };
const BAND_TONES = { auto_fill: "auto", needs_review: "review", reviewed: "reviewed", blank: "blank" } as const;

export function stepFor(status: JobSummary["status"]): number | undefined {
  return STEP_INDEX[status];
}

export default function Processing({ job, reached }: { job: JobSummary; reached: number }) {
  const failed = job.status === "failed";
  const current = failed ? reached : (STEP_INDEX[job.status] ?? 1);
  const percent = Math.round((current / (STEPS.length - 1)) * 100);
  const counts = Object.entries(job.counts) as [Band, number][];

  return (
    <main className="mx-auto w-full max-w-[640px] px-3 py-3 sm:px-5">
      <h1 className="text-2xl text-primary">{failed ? "Processing failed" : "Processing your form"}</h1>
      <p className="mt-1 text-sm break-all text-muted">{job.form_name}</p>

      <div className="mt-5 rounded-lg border border-border bg-surface p-5 shadow-card">
        <div className="flex justify-between text-sm">
          <span>
            Step {current + 1} of {STEPS.length}
          </span>
          <span className="tabular-nums text-muted">{percent}%</span>
        </div>
        <div role="progressbar" aria-label="Processing" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} className="mt-2 h-1.5 rounded-sm bg-surface-2">
          <div className={cn("h-1.5 origin-left rounded-sm transition-transform duration-300", failed ? "bg-danger" : "bg-primary")} style={{ transform: `scaleX(${percent / 100})` }} />
        </div>

        <ol className="mt-5">
          {STEPS.map((step, index) => {
            const done = index < current;
            const active = index === current;
            return (
              <li key={step} aria-current={active ? "step" : undefined} className="relative flex gap-3 pb-5 last:pb-0">
                {index < STEPS.length - 1 && <span aria-hidden="true" className={cn("absolute top-7 left-3 h-[calc(100%-1.75rem)] w-px", done ? "bg-primary" : "bg-border")} />}
                <span
                  aria-hidden="true"
                  className={cn(
                    "grid size-6 shrink-0 place-items-center rounded-full border text-xs tabular-nums",
                    done && "border-primary bg-primary text-primary-fg",
                    active && !failed && "step-active border-primary bg-surface text-primary",
                    active && failed && "border-danger bg-danger-wash text-danger",
                    !done && !active && "border-border-strong text-muted",
                  )}
                >
                  {done ? <Check size={14} /> : active && failed ? <XCircle size={14} /> : index + 1}
                </span>
                <span className={cn("text-sm leading-6", active ? "font-medium" : !done && "text-muted")}>
                  {step}
                  {active && <span className="sr-only">{failed ? " failed" : " in progress"}</span>}
                </span>
              </li>
            );
          })}
        </ol>

        {counts.length > 0 && (
          <div className="mt-5 flex flex-wrap gap-2 border-t border-border pt-4">
            {counts.map(([band, count]) => (
              <StatePill key={band} tone={BAND_TONES[band]}>
                <span className="tabular-nums">{count}</span> {BAND_LABELS[band]}
              </StatePill>
            ))}
          </div>
        )}
      </div>

      {failed ? (
        <div className="mt-4 space-y-3">
          <ErrorState message={job.error ?? "Processing failed."} />
          <ButtonLink href="/upload">Retry</ButtonLink>
        </div>
      ) : (
        <p className="mt-4 text-sm text-muted">This can take a few minutes. You can leave this page and return from History.</p>
      )}
    </main>
  );
}
