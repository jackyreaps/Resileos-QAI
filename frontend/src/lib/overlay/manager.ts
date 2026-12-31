import type { OverlayEvent } from "./bus";

export type OverlayLayer = {
  id: string;
  z: number;
  kind: "taint" | "approval" | "conflict" | "squad" | "eye" | "hint" | "toast" | "trial";
  agentId?: string;
  payload?: Record<string, unknown> | string | null;
};

export type OverlayToast = {
  id: string;
  title: string;
  detail?: string;
};

export type OverlaySnapshot = {
  layers: OverlayLayer[];
  eye: { blink: boolean; widen: boolean; red: boolean };
  hint: string;
  taint: string | null;
  squadTick: number;
  toasts: OverlayToast[];
};

const MAX_HINT_WORDS = 8;
export const KOKORO_VOLUME = 0.6;

export function clipHint(text: string): string {
  return text
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, MAX_HINT_WORDS)
    .join(" ");
}

export function speakKokoroHint(text: string): void {
  if (typeof window === "undefined") return;
  const clipped = clipHint(text);
  if (!clipped) return;
  void import("@/lib/speech/tts").then(({ speakHint }) => speakHint(clipped));
}

export function reduceOverlay(prev: OverlaySnapshot, event: OverlayEvent): OverlaySnapshot {
  const next: OverlaySnapshot = {
    layers: prev.layers.filter((layer) => layer.kind !== eventKind(event)),
    eye: { ...prev.eye, blink: false },
    hint: prev.hint,
    taint: prev.taint,
    squadTick: prev.squadTick,
    toasts: prev.toasts.slice(-4),
  };

  if (event.type === "taint_changed") {
    next.taint = event.taint || null;
    next.layers.push({
      id: "taint-badge",
      z: 5,
      kind: "taint",
      agentId: event.agentId,
      payload: event.taint || null,
    });
  }
  if (event.type === "approval_needed" || event.type === "gate") {
    next.eye.widen = true;
    next.hint = clipHint(event.hint || "Needs your OK");
    next.layers.push({
      id: "approval-card",
      z: 10,
      kind: "approval",
      agentId: event.agentId,
      payload: event.approval || {},
    });
  }
  if (event.type === "conflict" || event.type === "abstain") {
    next.eye.red = true;
    next.eye.widen = true;
    next.eye.blink = true;
    next.hint = clipHint(event.hint || (event.type === "abstain" ? "Does not know" : "Sources disagree"));
    next.layers.push({ id: "agent-eye-conflict", z: 6, kind: "conflict", agentId: event.agentId });
  }
  if (event.type === "step_done") {
    next.squadTick = prev.squadTick + 1;
    next.layers.push({
      id: "squad-card",
      z: 4,
      kind: "squad",
      agentId: event.agentId,
      payload: event.step || {},
    });
  }
  if (event.type === "state_change" || event.type === "zoom") {
    next.eye.blink = true;
    next.hint = clipHint(event.hint || event.state || "State updated");
    next.layers.push({ id: "agent-eye-state", z: 3, kind: "eye", agentId: event.agentId });
    next.layers.push({ id: "kokoro-hint", z: 7, kind: "hint", payload: next.hint });
  }
  if (event.type === "learning" || event.type === "consensus" || event.type === "commons" || event.type === "trial") {
    next.eye.blink = true;
    next.hint = clipHint(event.hint || event.title || "Updated");
    next.toasts = [
      ...next.toasts,
      {
        id: `${event.type}-${Date.now()}`,
        title: event.title || event.hint || "Updated",
        detail: event.detail,
      },
    ].slice(-4);
    next.layers.push({ id: `${event.type}-toast`, z: 8, kind: event.type === "trial" ? "trial" : "toast" });
  }

  next.layers.sort((a, b) => a.z - b.z);
  return next;
}

function eventKind(event: OverlayEvent): OverlayLayer["kind"] | "" {
  if (event.type === "taint_changed") return "taint";
  if (event.type === "approval_needed" || event.type === "gate") return "approval";
  if (event.type === "conflict" || event.type === "abstain") return "conflict";
  if (event.type === "step_done") return "squad";
  if (event.type === "state_change" || event.type === "zoom") return "eye";
  if (event.type === "trial") return "trial";
  if (event.type === "learning" || event.type === "consensus" || event.type === "commons") return "toast";
  return "";
}

export function dismissToast(prev: OverlaySnapshot, id: string): OverlaySnapshot {
  return { ...prev, toasts: prev.toasts.filter((toast) => toast.id !== id) };
}

export function clearEyeAlert(prev: OverlaySnapshot): OverlaySnapshot {
  return { ...prev, eye: { blink: false, widen: false, red: false } };
}

export const EMPTY_OVERLAY: OverlaySnapshot = {
  layers: [],
  eye: { blink: false, widen: false, red: false },
  hint: "",
  taint: null,
  squadTick: 0,
  toasts: [],
};
