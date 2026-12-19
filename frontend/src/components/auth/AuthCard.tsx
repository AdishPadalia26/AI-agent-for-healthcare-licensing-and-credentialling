"use client";

import Link from "next/link";
import React from "react";
import { getProviders, signIn } from "next-auth/react";
import { FcGoogle } from "react-icons/fc";
import { cn } from "@/lib/cn";
import { Button as BaseButton, INPUT_CLASS } from "@/components/ui";

type AuthCardProps = {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
};

export default function AuthCard({ title, subtitle, children, footer }: AuthCardProps) {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-4 py-10">
      <Link href="/" className="text-xl font-semibold">
        FormAI
      </Link>
      <div className="mt-5 rounded-lg border border-border bg-surface p-6 shadow-card">
        <h1 className="text-2xl">{title}</h1>
        {subtitle ? <p className="mt-1 text-muted">{subtitle}</p> : null}
        <div className="mt-6">{children}</div>
      </div>
      {footer ? <div className="mt-4 text-center text-sm text-muted">{footer}</div> : null}
    </main>
  );
}

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(INPUT_CLASS, "mt-1", className)} {...props} />;
}

export function Label({ className, ...props }: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cn("block text-sm font-medium", className)} {...props} />;
}

export function Button({ className, ...props }: React.ComponentProps<"button">) {
  return <BaseButton className={cn("w-full", className)} {...props} />;
}

export function OAuthRow() {
  const [enabled, setEnabled] = React.useState(false);

  React.useEffect(() => {
    getProviders()
      .then((providers) => setEnabled(Boolean(providers?.google)))
      .catch(() => setEnabled(false));
  }, []);

  if (!enabled) return null;

  return (
    <div className="border-t border-border pt-4">
      <BaseButton variant="secondary" className="w-full" onClick={() => signIn("google", { callbackUrl: "/home" })}>
        <FcGoogle className="text-xl" aria-hidden="true" />
        Continue with Google
      </BaseButton>
    </div>
  );
}
