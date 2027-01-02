import { api } from "@/lib/api";

type CacheRow = {
  at: number;
  value?: unknown;
  error?: Error;
  inflight?: Promise<unknown>;
  backoffUntil?: number;
};

const TTL_MS = 45_000;
const BACKOFF_MS = 60_000;
const cache = new Map<string, CacheRow>();

function keyFor(path: string, init?: RequestInit): string {
  return `${String(init?.method || "GET").toUpperCase()} ${path}`;
}

/** Shared SWR cache for passive hub previews. Dedupes in-flight GETs and backs off after a trial 429. */
export async function hubApi<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = String(init.method || "GET").toUpperCase();
  if (method !== "GET") return api<T>(path, init);
  const key = keyFor(path, init);
  const now = Date.now();
  const row = cache.get(key);
  if (row?.backoffUntil && row.backoffUntil > now && row.error) throw row.error;
  if (row?.value !== undefined && now - row.at < TTL_MS) return row.value as T;
  if (row?.inflight) return row.inflight as Promise<T>;

  const inflight = api<T>(path, init)
    .then((value) => {
      cache.set(key, { at: Date.now(), value });
      return value;
    })
    .catch((err: unknown) => {
      const error = err instanceof Error ? err : new Error("Live state is unavailable.");
      const status = typeof err === "object" && err && "status" in err ? Number((err as { status: number }).status) : 0;
      cache.set(key, {
        at: Date.now(),
        error,
        backoffUntil: status === 429 ? Date.now() + BACKOFF_MS : undefined,
      });
      throw error;
    });

  cache.set(key, { at: now, inflight, value: row?.value, error: row?.error, backoffUntil: row?.backoffUntil });
  return inflight;
}

export function resetHubCache(): void {
  cache.clear();
}
