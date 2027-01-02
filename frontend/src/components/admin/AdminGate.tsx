"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { loadSession } from "@/lib/session";

const TABS = [
  { href: "/admin", label: "Home" },
  { href: "/admin/reports", label: "Reports" },
  { href: "/admin/operator", label: "Operator" },
  { href: "/admin/knowledge", label: "Knowledge" },
  { href: "/admin/diagnostics", label: "Diagnostics" },
];

export function AdminGate({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<"loading" | "out" | "denied" | "ok">("loading");

  useEffect(() => {
    loadSession()
      .then((session) => {
        if (!session.signed_in) setState("out");
        else if (!session.admin) setState("denied");
        else setState("ok");
      })
      .catch(() => setState("out"));
  }, []);

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-6 px-4 py-10">
      <header>
        <p className="text-sm font-medium text-primary">Admin</p>
        <h1 className="text-3xl font-semibold">Site tools</h1>
        <p className="mt-2 text-muted-foreground">Regular visitors never see these tools. The server refuses anyone who is not an admin.</p>
      </header>
      <nav className="flex flex-wrap gap-2" aria-label="Admin sections">
        {TABS.map((tab) => (
          <Link key={tab.href} href={tab.href} className="rounded-full border border-border px-3 py-1 text-sm">
            {tab.label}
          </Link>
        ))}
      </nav>
      {state === "loading" ? <p className="text-sm text-muted-foreground">Checking the session…</p> : null}
      {state === "out" ? (
        <p className="text-sm">
          Sign in with an admin account. <Link href="/login?next=/admin" className="text-primary underline">Sign in</Link>
        </p>
      ) : null}
      {state === "denied" ? <p className="text-sm">This page is for site admins only.</p> : null}
      {state === "ok" ? children : null}
    </main>
  );
}
