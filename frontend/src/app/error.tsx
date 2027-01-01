"use client";

import { useEffect } from "react";

import { reportClientError } from "@/lib/telemetry";

export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    reportClientError({
      name: error.name,
      message: error.message,
      stack: error.stack,
      where: "app-error-boundary",
      path: typeof window !== "undefined" ? window.location.pathname : "/",
    });
  }, [error]);

  return (
    <div className="mx-auto max-w-lg px-4 py-16">
      <h1 className="text-xl font-semibold">This page hit a problem.</h1>
      <p className="mt-2 text-sm text-muted-foreground">You can try again. The owner is notified without your personal details.</p>
      <button type="button" className="mt-4 rounded-full bg-primary px-4 py-2 text-sm text-primary-foreground" onClick={reset}>
        Try again
      </button>
    </div>
  );
}
