"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

export function CredentialSetupModal({
  open,
  slotId,
  label,
  onClose,
  onBind,
}: {
  open: boolean;
  slotId: string;
  label: string;
  onClose: () => void;
  onBind: (secret: string) => Promise<void> | void;
}) {
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState(false);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-md rounded-2xl border border-border bg-card p-5 shadow-xl">
        <h2 className="text-lg font-medium">Bind credential</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {label} stays in the local vault. Portable .rslz exports never include the secret.
        </p>
        <label className="mt-4 block text-sm">
          {slotId}
          <input
            type="password"
            value={secret}
            onChange={(event) => setSecret(event.target.value)}
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            autoComplete="off"
          />
        </label>
        <div className="mt-4 flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="button"
            disabled={!secret || busy}
            onClick={async () => {
              setBusy(true);
              try {
                await onBind(secret);
                setSecret("");
                onClose();
              } finally {
                setBusy(false);
              }
            }}
          >
            Save to vault
          </Button>
        </div>
      </div>
    </div>
  );
}
