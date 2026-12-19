"use client";

import { useCallback, useEffect, useState } from "react";
import AdminDrawer from "@/components/admin-drawer";
import { Button, EmptyState, ErrorState, LoadingRows, PAGE_CLASS } from "@/components/ui";
import { ApiError, api, relativeTime, type AdminJob } from "@/lib/api";

export default function AdminDashboardPage() {
  const [jobs, setJobs] = useState<AdminJob[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<AdminJob | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setJobs((await api<{ jobs: AdminJob[] }>("admin/jobs")).jobs);
    } catch (err) {
      setError(err instanceof ApiError && err.status === 403 ? "You do not have admin access." : "Could not load applications.");
    }
  }, []);

  useEffect(() => void load(), [load]);

  const pending = jobs?.filter((job) => job.review_status === "pending") ?? [];

  return (
    <main className={PAGE_CLASS}>
      <h1 className="text-3xl text-primary">Admin Dashboard</h1>
      <p className="mt-1 text-muted">Review and manage practitioner license form applications</p>
      <h2 className="mt-6 mb-3 text-lg">Pending License Forms</h2>

      {error && <ErrorState message={error} onRetry={error.includes("access") ? undefined : load} />}
      {!jobs && !error && <LoadingRows label="Loading applications" />}
      {jobs && pending.length === 0 && <EmptyState title="No applications are waiting for review" />}
      {pending.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface shadow-card">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="border-b border-border text-muted">
                {["Applicant", "Form", "Submitted", "Action"].map((heading) => (
                  <th key={heading} scope="col" className="px-4 py-2.5 font-medium">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pending.map((job) => (
                <tr key={job.id} onClick={() => setSelected(job)} className="cursor-pointer border-b border-border last:border-b-0 hover:bg-surface-2">
                  <td className="px-4 py-3">
                    <p className="font-medium break-words">{job.applicant}</p>
                    <p className="text-xs break-all text-muted">{job.email}</p>
                  </td>
                  <td className="max-w-64 px-4 py-3 break-all">{job.form_name}</td>
                  <td className="px-4 py-3 whitespace-nowrap text-muted tabular-nums">{relativeTime(job.updated_at)}</td>
                  <td className="px-4 py-3">
                    <Button
                      variant="secondary"
                      onClick={(event) => {
                        event.stopPropagation();
                        setSelected(job);
                      }}
                    >
                      Review
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <AdminDrawer
        job={selected}
        onClose={() => setSelected(null)}
        onDecided={() => {
          setSelected(null);
          void load();
        }}
      />
    </main>
  );
}
