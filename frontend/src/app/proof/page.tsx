"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { TetherDiorama } from "@/components/dimension/TetherDiorama";
import { api } from "@/lib/api";

type VerifyResult = {
  ok?: boolean;
  valid?: boolean;
  reason?: string;
  detail?: string;
  receipt?: Record<string, unknown>;
};

export default function ProofPage() {
  const [raw, setRaw] = useState("");
  const [result, setResult] = useState<VerifyResult | null>(null);
  const [error, setError] = useState("");

  async function verify() {
    setError("");
    setResult(null);
    try {
      const parsed = JSON.parse(raw) as unknown;
      const receipt = parsed && typeof parsed === "object" && "receipt" in parsed ? (parsed as { receipt: unknown }).receipt : parsed;
      const data = await api<VerifyResult>("/api/proof", {
        method: "POST",
        body: JSON.stringify({ receipt }),
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify that receipt.");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Proof Verifier</h1>
        <p className="mt-2 text-muted-foreground">Paste a shared receipt. A changed receipt is reported as tampered. Private hubs cannot be looked up by hash.</p>
      </header>
      <TetherDiorama
        title="Receipt evidence"
        steps={[
          { id: "claim", label: "The answer" },
          { id: "sign", label: "The signature" },
          { id: "check", label: "Verified or tampered" },
        ]}
      />
      <textarea
        value={raw}
        onChange={(event) => setRaw(event.target.value)}
        placeholder='{"format":"resileos.proof.v1", ...}'
        className="min-h-56 rounded-2xl border border-border bg-card p-4 font-mono text-xs outline-none"
      />
      <Button type="button" onClick={() => void verify()}>
        Verify receipt
      </Button>
      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      {result ? (
        <div className="rounded-2xl border border-border bg-card p-4">
          <div className="text-lg font-medium">{result.valid ? "Verified" : "Tampered or incomplete"}</div>
          <p className="mt-1 text-sm text-muted-foreground">
            {result.valid ? "This receipt matches its signature." : result.detail || "This proof receipt is incomplete or was changed."}
          </p>
          {result.receipt ? (
            <pre className="mt-3 overflow-auto rounded-xl bg-muted p-3 font-mono text-xs">{JSON.stringify(result.receipt, null, 2)}</pre>
          ) : null}
        </div>
      ) : null}
    </main>
  );
}
