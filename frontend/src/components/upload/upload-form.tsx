"use client";

import { useState } from "react";
import { useSession } from "next-auth/react";
import { Button, ErrorState, PAGE_CLASS } from "@/components/ui";
import { api, uploadFile } from "@/lib/api";
import DropCard from "./drop-card";

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Good Morning" : hour < 18 ? "Good Afternoon" : "Good Evening";
}

export default function UploadForm({ onStarted }: { onStarted: (jobId: string) => void }) {
  const { data: session } = useSession();
  const [cv, setCv] = useState<File | null>(null);
  const [form, setForm] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    if (!cv || !form) {
      setError("Choose both a provider document and a fillable PDF form.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const [cvKey, formKey] = await Promise.all([uploadFile(cv), uploadFile(form)]);
      const job = await api<{ id: string }>("jobs", {
        method: "POST",
        body: JSON.stringify({ cv_key: cvKey, form_key: formKey, cv_name: cv.name, form_name: form.name }),
      });
      onStarted(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
      setBusy(false);
    }
  }

  return (
    <main className={PAGE_CLASS}>
      <h1 className="text-3xl text-primary">
        {greeting()}, {session?.user?.name ?? session?.user?.email ?? ""}
      </h1>
      <p className="mt-1 text-muted">Automate Healthcare Licensing &amp; Credentialing in Minutes</p>
      <div className="mt-6 grid gap-5 md:grid-cols-2">
        <DropCard
          id="upload-main"
          title="Provider document"
          hint="PDF, JPG, or PNG, up to 20 MB. Scans and images need a vision model such as Gemini."
          accept=".pdf,.jpg,.jpeg,.png"
          mimeTypes={["application/pdf", "image/jpeg", "image/png"]}
          typeError="Use a PDF, JPG, or PNG file."
          file={cv}
          onChange={setCv}
        />
        <DropCard
          id="upload-form"
          title="Fillable PDF form"
          hint="PDF with interactive form fields, up to 20 MB."
          accept=".pdf"
          mimeTypes={["application/pdf"]}
          typeError="The form must be a PDF file."
          file={form}
          onChange={setForm}
        />
      </div>
      {error && (
        <div className="mt-4">
          <ErrorState message={error} />
        </div>
      )}
      <Button onClick={start} disabled={busy} className="mt-6">
        {busy ? "Uploading..." : "Start extraction"}
      </Button>
    </main>
  );
}
