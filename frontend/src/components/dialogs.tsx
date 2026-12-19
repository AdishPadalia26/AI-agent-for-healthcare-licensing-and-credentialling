"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import { Button } from "@/components/ui";
import { cn } from "@/lib/cn";

/** Native dialog: focus trap, Escape, and focus return come from the browser. */
function NativeDialog({
  open,
  onClose,
  label,
  className,
  children,
}: {
  open: boolean;
  onClose: () => void;
  label: string;
  className: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog ref={ref} aria-label={label} onClose={onClose} className={cn("bg-surface text-foreground shadow-float", className)}>
      {open && children}
    </dialog>
  );
}

export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel,
  busy,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  children: ReactNode;
  confirmLabel: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <NativeDialog open={open} onClose={onCancel} label={title} className="m-auto w-[min(440px,calc(100vw-2rem))] rounded-lg p-6">
      <h2 className="text-lg">{title}</h2>
      <div className="mt-2 text-sm break-words text-muted">{children}</div>
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="secondary" onClick={onCancel} autoFocus>
          Cancel
        </Button>
        <Button variant="danger" onClick={onConfirm} disabled={busy}>
          {busy ? "Working..." : confirmLabel}
        </Button>
      </div>
    </NativeDialog>
  );
}

export function Drawer({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  return (
    <NativeDialog
      open={open}
      onClose={onClose}
      label={title}
      className="ml-auto mr-0 my-0 h-dvh max-h-dvh w-[min(760px,100vw)] max-w-none border-l border-border"
    >
      <div className="flex h-full flex-col">
        <header className="flex min-h-14 items-center justify-between gap-3 border-b border-border px-5">
          <h2 className="truncate text-lg">{title}</h2>
          <Button variant="ghost" aria-label="Close" onClick={onClose} className="px-2">
            <X size={18} aria-hidden="true" />
          </Button>
        </header>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </NativeDialog>
  );
}
