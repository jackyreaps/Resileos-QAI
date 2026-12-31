const recent = new Map<string, number>();

function allowed(key: string): boolean {
  const now = Date.now();
  const last = recent.get(key) || 0;
  if (now - last < 15_000) return false;
  recent.set(key, now);
  return true;
}

function trim(value: unknown, limit = 400): string {
  return String(value || "")
    .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[redacted]")
    .replace(/(bearer\s+)[A-Z0-9._\-+/=]{8,}/gi, "$1[redacted]")
    .slice(0, limit);
}

export function reportClientError(input: {
  name?: string;
  message?: string;
  stack?: string;
  where?: string;
  path?: string;
  kind?: string;
  status?: number;
}): void {
  if (typeof window === "undefined") return;
  const path = trim(input.path || window.location.pathname, 160);
  const key = `${input.kind || "frontend"}:${input.name || ""}:${path}:${trim(input.message, 80)}`;
  if (!allowed(key)) return;
  const body = {
    kind: input.kind || "frontend",
    name: trim(input.name || "FrontendError", 80),
    message: trim(input.message || "Something went wrong.", 240),
    stack: trim(input.stack || "", 800),
    where: trim(input.where || path, 160),
    path,
    status: input.status || 0,
  };
  void import("@/lib/session")
    .then(({ csrfHeaders }) => csrfHeaders({ "content-type": "application/json" }, "POST"))
    .catch(() => new Headers({ "content-type": "application/json" }))
    .then((headers) =>
      fetch("/api/telemetry/error", {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        credentials: "same-origin",
        keepalive: true,
      }),
    )
    .catch(() => undefined);
}

export function installWindowErrorReporting(): () => void {
  if (typeof window === "undefined") return () => undefined;
  const onError = (event: ErrorEvent) => {
    reportClientError({
      name: event.error?.name || "Error",
      message: event.message,
      stack: event.error?.stack,
      where: event.filename || window.location.pathname,
      path: window.location.pathname,
    });
  };
  const onReject = (event: PromiseRejectionEvent) => {
    const reason = event.reason;
    reportClientError({
      name: reason?.name || "UnhandledRejection",
      message: reason?.message || String(reason || "Unhandled rejection"),
      stack: reason?.stack,
      where: window.location.pathname,
      path: window.location.pathname,
    });
  };
  window.addEventListener("error", onError);
  window.addEventListener("unhandledrejection", onReject);
  return () => {
    window.removeEventListener("error", onError);
    window.removeEventListener("unhandledrejection", onReject);
  };
}
