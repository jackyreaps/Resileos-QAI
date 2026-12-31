"use client";

import { FormEvent, Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import { rememberCsrf } from "@/lib/session";

function safeNext(value: string | null): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/login") || value.startsWith("/api/")) {
    return "/account";
  }
  return value;
}

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function signIn(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const res = await fetch("/api/session/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = (await res.json().catch(() => ({}))) as { detail?: string; csrf?: string };
      if (!res.ok) {
        setMessage(body.detail || "Could not sign in.");
        return;
      }
      rememberCsrf(body.csrf);
      router.push(next);
    } catch {
      setMessage("Could not reach the sign-in service.");
    } finally {
      setBusy(false);
    }
  }

  async function sendLink() {
    setBusy(true);
    setMessage("");
    try {
      const res = await fetch("/api/session/magic-link", {
        method: "POST",
        credentials: "same-origin",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email, purpose: "login" }),
      });
      const body = (await res.json().catch(() => ({}))) as { detail?: string };
      if (!res.ok) {
        setMessage(body.detail || "Could not send a sign-in link.");
        return;
      }
      setMessage("Check your email for a one-time sign-in link.");
    } catch {
      setMessage("Could not reach the sign-in service.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-md flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Sign in</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Use your email and password, or ask for a one-time link. Chat still works signed out on the daily trial.
        </p>
      </header>
      <form className="space-y-4 rounded-2xl border border-border bg-card p-5" onSubmit={signIn}>
        <label className="block text-sm">
          Email
          <input
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
        </label>
        <label className="block text-sm">
          Password
          <input
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy}>
            Sign in
          </Button>
          <Button type="button" variant="outline" disabled={busy || !email} onClick={sendLink}>
            Email me a link
          </Button>
        </div>
        {message ? <p className="text-sm text-muted-foreground">{message}</p> : null}
      </form>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-muted-foreground">Opening sign in…</div>}>
      <LoginForm />
    </Suspense>
  );
}
