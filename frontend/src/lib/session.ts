let csrfToken = "";

export function rememberCsrf(token: string | undefined) {
  csrfToken = typeof token === "string" ? token : "";
}

export function currentCsrf(): string {
  return csrfToken;
}

export async function loadSession(): Promise<{ signed_in?: boolean; csrf?: string; email?: string; admin?: boolean }> {
  const res = await fetch("/api/session/me", { credentials: "same-origin" });
  const body = (await res.json().catch(() => ({}))) as { signed_in?: boolean; csrf?: string; email?: string; admin?: boolean };
  rememberCsrf(body.csrf);
  return body;
}

export async function csrfHeaders(init: HeadersInit | undefined, method: string): Promise<Headers> {
  const headers = new Headers(init);
  const verb = method.toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(verb)) {
    if (!csrfToken) await loadSession();
    if (csrfToken) headers.set("x-csrf-token", csrfToken);
  }
  return headers;
}
