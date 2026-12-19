"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { FileText, UploadCloud, X } from "lucide-react";
import { Skeleton } from "@/components/ui";
import { formatBytes } from "@/lib/api";
import { cn } from "@/lib/cn";

const PdfThumb = dynamic(() => import("./pdf-thumb"), { ssr: false, loading: () => <Skeleton className="h-[72px] w-14" /> });

const MAX_BYTES = 20 * 1024 * 1024;

function Thumbnail({ file }: { file: File }) {
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!file.type.startsWith("image/")) return;
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);

  return (
    <div className="grid h-[72px] w-14 shrink-0 place-items-center overflow-hidden rounded-sm border border-border bg-surface-2">
      {file.type === "application/pdf" ? (
        <PdfThumb file={file} />
      ) : url ? (
        // eslint-disable-next-line @next/next/no-img-element -- a local object URL cannot use next/image
        <img src={url} alt="" className="h-full w-full object-cover" />
      ) : (
        <FileText className="text-muted" aria-hidden="true" />
      )}
    </div>
  );
}

export default function DropCard({
  id,
  title,
  hint,
  accept,
  mimeTypes,
  typeError,
  file,
  onChange,
}: {
  id: string;
  title: string;
  hint: string;
  accept: string;
  mimeTypes: string[];
  typeError: string;
  file: File | null;
  onChange: (file: File | null) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function choose(next: File | undefined) {
    if (!next) return;
    if (!mimeTypes.includes(next.type)) {
      setError(typeError);
      return;
    }
    if (next.size > MAX_BYTES) {
      setError(`${next.name} is larger than 20 MB.`);
      return;
    }
    setError(null);
    onChange(next);
  }

  function remove() {
    if (input.current) input.current.value = "";
    setError(null);
    onChange(null);
  }

  return (
    <div className="min-w-0">
      <input
        ref={input}
        id={id}
        type="file"
        accept={accept}
        aria-describedby={`${id}-hint`}
        className="peer sr-only"
        onChange={(event) => choose(event.target.files?.[0])}
      />
      <label
        htmlFor={id}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          choose(event.dataTransfer.files[0]);
        }}
        className={cn(
          "flex min-h-44 flex-col justify-center rounded-lg border bg-surface p-5 transition-colors duration-150 peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-primary",
          dragging ? "border-primary bg-surface-2" : file ? "border-border" : "border-dashed border-border-strong hover:border-primary",
        )}
      >
        <span className="font-semibold">{title}</span>
        {file ? (
          <span className="mt-3 flex items-center gap-3">
            <Thumbnail file={file} />
            <span className="min-w-0">
              <span className="block text-sm font-medium break-all">{file.name}</span>
              <span className="block text-sm tabular-nums text-muted">{formatBytes(file.size)}</span>
            </span>
          </span>
        ) : (
          <span className="mt-3 flex items-center gap-2 text-sm text-muted">
            <UploadCloud size={18} aria-hidden="true" />
            Drag a file here, or click to browse
          </span>
        )}
      </label>
      <div className="mt-1.5 flex items-start justify-between gap-3">
        <p id={`${id}-hint`} className="text-sm text-muted">
          {hint}
        </p>
        {file && (
          <button
            type="button"
            aria-label={`Remove ${file.name}`}
            onClick={remove}
            className="inline-flex min-h-8 shrink-0 items-center gap-1 text-sm font-medium text-danger"
          >
            <X size={14} aria-hidden="true" />
            Remove
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="mt-1 text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
