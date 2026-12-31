"use client";

import { useEffect, useState } from "react";

import { AdminGate } from "@/components/admin/AdminGate";
import { Button } from "@/components/ui/button";
import { csrfHeaders } from "@/lib/session";

type Report = { id?: string; title?: string; status?: string; summary?: string };

export default function AdminReportsPage() {
  const [rows, setRows] = useState<Report[]>([]);
  const [message, setMessage] = useState("");

  async function load() {
    const res = await fetch("/api/session/reports", { credentials: "same-origin" });
    const data = (await res.json().catch(() => ({}))) as { reports?: Report[]; detail?: string };
    if (!res.ok) {
      setMessage(data.detail || "Could not load reports.");
      return;
    }
    setRows(data.reports || []);
  }

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      load().catch(() => setMessage("Could not load reports."));
    });
    return () => window.cancelAnimationFrame(frame);
  }, []);

  async function decide(id: string, action: "approve" | "reject") {
    const res = await fetch(`/api/session/reports/${action}`, {
      method: "POST",
      credentials: "same-origin",
      headers: await csrfHeaders({ "content-type": "application/json" }, "POST"),
      body: JSON.stringify({ id }),
    });
    const data = (await res.json().catch(() => ({}))) as { detail?: string };
    setMessage(res.ok ? `${action} recorded. This page never changes code.` : data.detail || "Could not save that decision.");
    await load();
  }

  return (
    <AdminGate>
      <p className="text-sm text-muted-foreground">Approving only marks a proposal for a later change. It never edits code from this page.</p>
      {message ? <p className="text-sm">{message}</p> : null}
      <ul className="grid gap-3">
        {rows.map((row) => (
          <li key={row.id || row.title} className="rounded-2xl border border-border bg-card p-4">
            <div className="font-medium">{row.title || row.id}</div>
            <p className="text-sm text-muted-foreground">{row.summary || row.status}</p>
            {row.id ? (
              <div className="mt-3 flex gap-2">
                <Button size="sm" type="button" onClick={() => decide(row.id!, "approve")}>
                  Approve
                </Button>
                <Button size="sm" type="button" variant="outline" onClick={() => decide(row.id!, "reject")}>
                  Reject
                </Button>
              </div>
            ) : null}
          </li>
        ))}
      </ul>
      {!rows.length ? <p className="text-sm text-muted-foreground">No reports waiting.</p> : null}
    </AdminGate>
  );
}
