"use client";

import { useEffect, useState } from "react";

import { AdminGate } from "@/components/admin/AdminGate";

export default function AdminDiagnosticsPage() {
  const [health, setHealth] = useState("");
  const [ready, setReady] = useState("");

  useEffect(() => {
    fetch("/api/health")
      .then((res) => res.json())
      .then((data) => setHealth(JSON.stringify(data, null, 2)))
      .catch(() => setHealth("Health check failed."));
    fetch("/api/session/v1/ready", { credentials: "same-origin" })
      .then((res) => res.text())
      .then(setReady)
      .catch(() => setReady("Ready check failed."));
  }, []);

  return (
    <AdminGate>
      <p className="text-sm text-muted-foreground">Health checks and raw responses, shown as-is.</p>
      <h2 className="font-medium">Site health</h2>
      <pre className="overflow-auto rounded-2xl bg-muted p-3 text-xs">{health || "Reading…"}</pre>
      <h2 className="font-medium">API ready</h2>
      <pre className="overflow-auto rounded-2xl bg-muted p-3 text-xs">{ready || "Reading…"}</pre>
    </AdminGate>
  );
}
