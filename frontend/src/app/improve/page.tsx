"use client";

import { useEffect, useState } from "react";

type QueueItem = {
  fingerprint?: string;
  class?: string;
  title?: string;
  summary?: string;
  status?: string;
  where?: string;
  evidence?: { count?: number; last_seen?: string };
  github_issue?: string;
};

type QueueStatus = {
  plain?: string;
  items?: QueueItem[];
  sinks?: { webhook?: boolean; email?: boolean; github?: boolean };
  detail?: string;
};

export default function ImproveQueuePage() {
  const [data, setData] = useState<QueueStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    void fetch("/api/improve/queue", { credentials: "same-origin" })
      .then(async (res) => {
        const body = (await res.json().catch(() => ({}))) as QueueStatus;
        if (!res.ok) {
          setError(body.detail || "This page is for the owner.");
          return;
        }
        setData(body);
      })
      .catch(() => setError("Could not load the improvement queue."));
  }, []);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <div>
        <h1 className="text-2xl font-semibold">Improvement queue</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Reports from the app, the Report a problem button, and inbound mail land here. Sinks are optional.
        </p>
      </div>
      {error ? <p className="rounded-2xl border border-border p-4 text-sm">{error}</p> : null}
      {data ? (
        <>
          <p className="text-sm">{data.plain}</p>
          <p className="text-xs text-muted-foreground">
            Email copy: {data.sinks?.email ? "on" : "off"}. GitHub issues: {data.sinks?.github ? "on" : "off"}. Assistant
            webhook: {data.sinks?.webhook ? "on" : "off"}.
          </p>
          <ul className="space-y-3">
            {(data.items || []).map((item) => (
              <li key={item.fingerprint} className="rounded-2xl border border-border bg-card p-4">
                <p className="text-xs uppercase tracking-wide text-muted-foreground">
                  {item.class || "bug"} · {item.status || "queued"} · seen {item.evidence?.count || 1} time(s)
                </p>
                <h2 className="mt-1 font-medium">{item.title}</h2>
                <p className="mt-1 text-sm text-muted-foreground">{item.summary}</p>
                <p className="mt-2 text-xs text-muted-foreground">Where: {item.where}</p>
                {item.github_issue ? (
                  <a className="mt-2 inline-block text-sm text-primary" href={item.github_issue}>
                    Open GitHub issue
                  </a>
                ) : null}
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </main>
  );
}
