import { csrfHeaders } from "./session";
import { friendlyApiMessage } from "./trial";

export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(message: string, status: number, body: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = String(init.method || "GET");
  const headers = await csrfHeaders(init.headers, method);
  if (init.body && !headers.has("content-type") && !(init.body instanceof FormData)) {
    headers.set("content-type", "application/json");
  }
  const res = await fetch(path, {
    ...init,
    headers,
    credentials: "same-origin",
  });
  const contentType = res.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await res.json().catch(() => null) : await res.text();
  if (!res.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? String((body as { detail: unknown }).detail)
        : `Request failed (${res.status})`;
    if (typeof window !== "undefined" && !path.includes("/api/telemetry/error")) {
      void import("@/lib/telemetry").then(({ reportClientError }) => {
        reportClientError({
          kind: "failed_api",
          name: "ApiError",
          message: detail,
          path,
          status: res.status,
          where: path,
        });
      });
    }
    throw new ApiError(friendlyApiMessage(res.status, body, detail), res.status, body);
  }
  return body as T;
}

export function sessionUrl(path: string): string {
  return `/api/session/v1/${path.replace(/^\//, "")}`;
}
