"use client";

import { useEffect } from "react";

import { reportClientError } from "@/lib/telemetry";

export default function GlobalError({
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
      where: "global-error-boundary",
      path: typeof window !== "undefined" ? window.location.pathname : "/",
    });
  }, [error]);

  return (
    <html lang="en">
      <body>
        <div style={{ padding: 24, fontFamily: "sans-serif" }}>
          <h1>Resileos hit a problem.</h1>
          <p>You can try again. No personal details are sent with the report.</p>
          <button type="button" onClick={reset}>
            Try again
          </button>
        </div>
      </body>
    </html>
  );
}
