"use client";

import { useState } from "react";

import { AdminGate } from "@/components/admin/AdminGate";
import { Button } from "@/components/ui/button";
import { api, sessionUrl } from "@/lib/api";

export default function AdminKnowledgePage() {
  const [text, setText] = useState("");
  const [result, setResult] = useState("");

  async function ask() {
    try {
      const reply = await api<Record<string, unknown>>(sessionUrl("query"), {
        method: "POST",
        body: JSON.stringify({ query: text }),
      });
      setResult(JSON.stringify(reply, null, 2));
    } catch (err) {
      setResult(err instanceof Error ? err.message : "Could not check that fact.");
    }
  }

  return (
    <AdminGate>
      <p className="text-sm text-muted-foreground">Check a saved fact. Writes still go through the same accuracy checks as Chat.</p>
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        className="min-h-28 rounded-2xl border border-border bg-card p-3 text-sm"
        placeholder="Ask about a saved fact"
      />
      <Button type="button" onClick={ask}>
        Check fact
      </Button>
      {result ? <pre className="overflow-auto rounded-2xl bg-muted p-3 text-xs">{result}</pre> : null}
    </AdminGate>
  );
}
