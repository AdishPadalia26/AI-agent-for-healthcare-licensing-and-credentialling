"use client";

import { Document, Page } from "react-pdf";
import "@/lib/pdf";
import { Skeleton } from "@/components/ui";

export default function PdfThumb({ file }: { file: File }) {
  return (
    <Document file={file} loading={<Skeleton className="h-[72px] w-14" />} error={null}>
      <Page pageNumber={1} width={56} renderTextLayer={false} renderAnnotationLayer={false} />
    </Document>
  );
}
