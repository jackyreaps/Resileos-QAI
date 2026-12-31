"use client";

import { FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { csrfHeaders } from "@/lib/session";

export function ReportProblem() {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setStatus("");
    try {
      const headers = await csrfHeaders({ "content-type": "application/json" }, "POST");
      const res = await fetch("/api/improve/report", {
        method: "POST",
        headers,
        credentials: "same-origin",
        body: JSON.stringify({
          title: "Reported problem",
          message,
          path: window.location.pathname,
        }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatus(typeof body.detail === "string" ? body.detail : "Could not send that report.");
      } else {
        setStatus("Thanks. The report is in the improvement queue.");
        setMessage("");
      }
    } catch {
      setStatus("Could not send that report.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative">
      <Button type="button" variant="ghost" size="sm" onClick={() => setOpen((value) => !value)}>
        Report a problem
      </Button>
      {open ? (
        <form
          onSubmit={onSubmit}
          className="absolute right-0 z-50 mt-2 w-72 rounded-2xl border border-border bg-card p-3 shadow-xl"
        >
          <label className="text-sm font-medium" htmlFor="report-problem">
            What went wrong?
          </label>
          <textarea
            id="report-problem"
            className="mt-2 h-24 w-full rounded-xl border border-border bg-background p-2 text-sm"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            required
            maxLength={800}
          />
          <div className="mt-2 flex items-center justify-between gap-2">
            <Button type="submit" size="sm" disabled={busy || !message.trim()}>
              Send
            </Button>
            <button type="button" className="text-xs text-muted-foreground" onClick={() => setOpen(false)}>
              Close
            </button>
          </div>
          {status ? <p className="mt-2 text-xs text-muted-foreground">{status}</p> : null}
        </form>
      ) : null}
    </div>
  );
}
