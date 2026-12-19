"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import ReviewWorkspace from "@/components/review/review-workspace";
import { ButtonLink, ErrorState, LoadingRows, PAGE_CLASS } from "@/components/ui";
import Processing, { stepFor } from "@/components/upload/processing";
import UploadForm from "@/components/upload/upload-form";
import { api, type JobDetail } from "@/lib/api";

const POLL_MS = 2000;

function isFinished(job: JobDetail) {
  return ["needs_review", "completed", "failed"].includes(job.status);
}

function Loading() {
  return (
    <main className={PAGE_CLASS}>
      <LoadingRows label="Loading application" />
    </main>
  );
}

function UploadPage() {
  const router = useRouter();
  const jobId = useSearchParams().get("job");
  const [job, setJob] = useState<JobDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reached = useRef(1);

  const load = useCallback(async (id: string) => {
    try {
      const next = await api<JobDetail>(`jobs/${id}`);
      reached.current = stepFor(next.status) ?? reached.current;
      setJob(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load this application");
    }
  }, []);

  useEffect(() => {
    setJob(null);
    setError(null);
    reached.current = 1;
    if (jobId) void load(jobId);
  }, [jobId, load]);

  useEffect(() => {
    if (!jobId || !job || isFinished(job)) return;
    const timer = setTimeout(() => void load(jobId), POLL_MS);
    return () => clearTimeout(timer);
  }, [job, jobId, load]);

  if (!jobId) return <UploadForm onStarted={(id) => router.push(`/upload?job=${id}`)} />;
  if (error) {
    return (
      <main className={PAGE_CLASS}>
        <ErrorState message={error} onRetry={() => { setError(null); void load(jobId); }} />
        <ButtonLink href="/upload" variant="secondary" className="mt-3">
          Start over
        </ButtonLink>
      </main>
    );
  }
  if (!job) return <Loading />;
  if (job.status === "failed" || !isFinished(job)) return <Processing job={job} reached={reached.current} />;
  return <ReviewWorkspace job={job} onChanged={setJob} onBack={() => router.push("/upload")} />;
}

export default function Upload() {
  return (
    <Suspense fallback={<Loading />}>
      <UploadPage />
    </Suspense>
  );
}
