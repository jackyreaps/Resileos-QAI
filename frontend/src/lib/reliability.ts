import { api } from "@/lib/api";
import { hubApi } from "@/lib/hub-cache";

export type ComputeStatus = {
  nodes: Array<{ node_id: string; capacity: number }>;
  inflight: number;
  completed: number;
  shedder: {
    paused_nodes: string[];
    paused_global: boolean;
    threshold: number;
    window_seconds: number;
  };
  settlement: {
    pending: number;
    batch_size: number;
    settled_batches: number;
    decay_ratio: number;
    balances: Record<string, number>;
  };
};

export type GuardStatus = {
  events: number;
  latest: { status?: string; reasons?: string[]; gate?: string } | null;
  window_seconds: number;
  hooks: Array<{ queued?: boolean; improve_present?: boolean; hook?: string; plain?: string }>;
};

export type TunerStatus = {
  metrics: number;
  suggestions: Array<{
    id: string;
    status: string;
    plain?: string;
    proposed?: Record<string, number>;
  }>;
  approved: { id?: string; params?: Record<string, number> } | null;
  params: Record<string, number>;
};

export function fetchComputeStatus() {
  return hubApi<ComputeStatus>("/api/v1/compute/status");
}

export function fetchGuardStatus() {
  return hubApi<GuardStatus>("/api/v1/guard/status");
}

export function fetchGuardReport() {
  return api<{ anomaly: boolean; abstain: number; events: number; window_minutes: number }>(
    "/api/v1/guard/report",
  );
}

export function fetchTunerStatus() {
  return hubApi<TunerStatus>("/api/v1/tuner/status");
}

export function suggestTuner() {
  return api<TunerStatus["suggestions"][number]>("/api/v1/tuner/suggest", { method: "POST" });
}

export function approveTuner(suggestionId: string) {
  return api("/api/v1/tuner/approve", {
    method: "POST",
    body: JSON.stringify({ suggestion_id: suggestionId, human: true }),
  });
}

export function fetchSpectralStatus() {
  return api<{ ok: boolean; routes: string[] }>("/api/v1/spectral/status");
}

export function crawlHttp(url: string) {
  return api<{ status: string; attestation: string; content: string; reason?: string }>(
    "/api/v1/spectral/crawl/http",
    { method: "POST", body: JSON.stringify({ url, timeout: 8 }) },
  );
}
