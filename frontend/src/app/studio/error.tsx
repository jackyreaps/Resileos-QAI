"use client";

import { useEffect } from "react";

import { reportClientError } from "@/lib/telemetry";

export default function StudioError({ error, reset }: { error: Error; reset: () => void }) {
  useEffect(() => {
    reportClientError({
      name: error.name,
      message: error.message,
      stack: error.stack,
      where: "studio-error-boundary",
    });
  }, [error]);
  return (
    <div className="rounded-2xl border border-border p-4">
      <p className="text-sm">Studio could not load this view.</p>
      <button type="button" className="mt-3 rounded-full bg-primary px-3 py-1 text-sm text-primary-foreground" onClick={reset}>
        Retry
      </button>
    </div>
  );
}
