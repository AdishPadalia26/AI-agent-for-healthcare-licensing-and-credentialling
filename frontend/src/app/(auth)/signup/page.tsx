"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { signIn } from "next-auth/react";
import AuthCard, { Button, Input, Label, OAuthRow } from "@/components/auth/AuthCard";
import { LINK_CLASS } from "@/components/ui";

const FIELDS = [
  { id: "name", label: "Full name", type: "text", autoComplete: "name" },
  { id: "email", label: "Email", type: "email", autoComplete: "email" },
  { id: "password", label: "Password", type: "password", autoComplete: "new-password" },
  { id: "confirm", label: "Confirm password", type: "password", autoComplete: "new-password" },
] as const;

export default function SignupPage() {
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (form.password.length < 8) {
      setError("Password must be at least 8 characters");
      return;
    }
    if (form.password !== form.confirm) {
      setError("Passwords do not match");
      return;
    }

    setLoading(true);
    try {
      const res = await fetch("/api/auth/signup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: form.name, email: form.email, password: form.password }),
      });
      if (!res.ok) throw new Error((await res.json()).error ?? "Could not create account");
      const result = await signIn("credentials", { email: form.email, password: form.password, redirect: false });
      if (!result?.ok) throw new Error("Account created, but sign in failed");
      router.push("/home");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign up failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthCard
      title="Create your account"
      subtitle="Start using the app in minutes"
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className={LINK_CLASS}>
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-5">
        {FIELDS.map((field) => (
          <div key={field.id}>
            <Label htmlFor={field.id}>{field.label}</Label>
            <Input
              id={field.id}
              type={field.type}
              autoComplete={field.autoComplete}
              required
              value={form[field.id]}
              onChange={(e) => setForm((f) => ({ ...f, [field.id]: e.target.value }))}
            />
          </div>
        ))}
        {error && (
          <p role="alert" className="text-danger">
            {error}
          </p>
        )}
        <Button type="submit" disabled={loading}>
          {loading ? "Creating..." : "Create account"}
        </Button>
        <OAuthRow />
      </form>
    </AuthCard>
  );
}
