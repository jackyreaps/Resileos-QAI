"use client";

import { useEffect, useState } from "react";

import { AdminGate } from "@/components/admin/AdminGate";
import { api, sessionUrl } from "@/lib/api";

export default function AdminOperatorPage() {
  const [payload, setPayload] = useState("");

  useEffect(() => {
    api<Record<string, unknown>>(sessionUrl("state/telemetry"))
      .then((data) => setPayload(JSON.stringify(data, null, 2)))
      .catch((err: Error) => setPayload(err.message));
  }, []);

  return (
    <AdminGate>
      <p className="text-sm text-muted-foreground">Live telemetry for the current session. Checkpoint restore stays on the account tools.</p>
      <pre className="overflow-auto rounded-2xl bg-muted p-3 text-xs">{payload || "Reading telemetry…"}</pre>
    </AdminGate>
  );
}
