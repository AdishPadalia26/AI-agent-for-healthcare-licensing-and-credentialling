"use client";

import Link from "next/link";
import { useEffect, useState, type ComponentProps, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { AlertTriangle, CheckCircle2, Clock, Inbox, Minus, UserCheck, XCircle, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/cn";

const BUTTON_BASE =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-full border px-5 py-1.5 text-sm font-medium transition-colors duration-150 disabled:opacity-50";

const BUTTON_VARIANTS = {
  primary: "border-primary bg-primary text-primary-fg hover:border-primary-hover hover:bg-primary-hover",
  secondary: "border-border-strong bg-surface text-foreground hover:bg-surface-2",
  danger: "border-danger bg-surface text-danger hover:bg-danger-wash",
  ghost: "border-transparent bg-transparent text-foreground hover:bg-surface-2",
};

type Variant = keyof typeof BUTTON_VARIANTS;

export function Button({ variant = "primary", className, type = "button", ...props }: ComponentProps<"button"> & { variant?: Variant }) {
  return <button type={type} className={cn(BUTTON_BASE, BUTTON_VARIANTS[variant], className)} {...props} />;
}

export function ButtonLink({ variant = "primary", className, ...props }: ComponentProps<typeof Link> & { variant?: Variant }) {
  return <Link className={cn(BUTTON_BASE, BUTTON_VARIANTS[variant], className)} {...props} />;
}

const STATE_TONES: Record<string, { className: string; icon: LucideIcon }> = {
  auto: { className: "bg-ok-wash text-ok", icon: CheckCircle2 },
  review: { className: "bg-warn-wash text-warn", icon: AlertTriangle },
  reviewed: { className: "bg-surface-2 text-accent", icon: UserCheck },
  blank: { className: "bg-blank-wash text-blank", icon: Minus },
  failed: { className: "bg-danger-wash text-danger", icon: XCircle },
  pending: { className: "bg-surface-2 text-muted", icon: Clock },
};

export type StateTone = "auto" | "review" | "reviewed" | "blank" | "failed" | "pending";

export function StatePill({ tone, children }: { tone: StateTone; children: ReactNode }) {
  const { className, icon: Icon } = STATE_TONES[tone];
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap", className)}>
      <Icon size={13} aria-hidden="true" />
      {children}
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("skeleton rounded-sm", className)} />;
}

export function LoadingRows({ rows = 4, label = "Loading" }: { rows?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-3">
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-14 w-full" />
      ))}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-border-strong px-6 py-12 text-center">
      <Inbox className="mx-auto text-muted" aria-hidden="true" />
      <h2 className="mt-3 text-base">{title}</h2>
      {children && <p className="mt-1 text-sm text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-md bg-danger-wash px-4 py-3 text-danger">
      <span className="flex items-center gap-2">
        <XCircle size={18} aria-hidden="true" />
        {message}
      </span>
      {onRetry && (
        <Button variant="danger" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

function TopbarPortal({ targetId, children }: { targetId: string; children: ReactNode }) {
  const [target, setTarget] = useState<HTMLElement | null>(null);
  useEffect(() => setTarget(document.getElementById(targetId)), [targetId]);
  return target ? createPortal(children, target) : null;
}

/** Puts page actions in the app shell's top bar. */
export function TopbarActions({ children }: { children: ReactNode }) {
  return <TopbarPortal targetId="topbar-actions">{children}</TopbarPortal>;
}

/** Adds a last breadcrumb segment for the current record. */
export function TopbarCrumb({ children }: { children: ReactNode }) {
  return <TopbarPortal targetId="topbar-crumb">{children}</TopbarPortal>;
}

export const INPUT_CLASS =
  "block min-h-10 w-full rounded-md border border-border-strong bg-surface px-3 py-1.5 text-foreground placeholder:text-muted";

export const LINK_CLASS = "font-medium text-primary underline underline-offset-4 hover:text-primary-hover";

export const PAGE_CLASS = "mx-auto w-full max-w-[1400px] px-3 py-3 sm:px-5";
