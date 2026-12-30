import type { OverlayEvent } from "./bus";

export type OverlayLayer = {
  id: string;
  z: number;
  kind: "taint" | "approval" | "conflict" | "squad" | "eye" | "hint";
  agentId?: string;
  payload?: Record<string, unknown> | string | null;
};

export type OverlaySnapshot = {
  layers: OverlayLayer[];
  eye: { blink: boolean; widen: boolean; red: boolean };
  hint: string;
  taint: string | null;
  squadTick: number;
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
  if (typeof window === "undefined" || !window.speechSynthesis) return;
  const clipped = clipHint(text);
  if (!clipped) return;
  const utterance = new SpeechSynthesisUtterance(clipped);
  utterance.volume = KOKORO_VOLUME;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
}

export function reduceOverlay(prev: OverlaySnapshot, event: OverlayEvent): OverlaySnapshot {
  const next: OverlaySnapshot = {
    layers: prev.layers.filter((layer) => layer.kind !== eventKind(event)),
    eye: { ...prev.eye },
    hint: prev.hint,
    taint: prev.taint,
    squadTick: prev.squadTick,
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
  if (event.type === "approval_needed") {
    next.layers.push({
      id: "approval-card",
      z: 10,
      kind: "approval",
      agentId: event.agentId,
      payload: event.approval || {},
    });
  }
  if (event.type === "conflict") {
    next.eye.red = true;
    next.eye.widen = true;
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
  if (event.type === "state_change") {
    next.eye.blink = true;
    next.hint = clipHint(event.hint || event.state || "State updated");
    next.layers.push({ id: "agent-eye-state", z: 3, kind: "eye", agentId: event.agentId });
    next.layers.push({ id: "kokoro-hint", z: 7, kind: "hint", payload: next.hint });
  }

  next.layers.sort((a, b) => a.z - b.z);
  return next;
}

function eventKind(event: OverlayEvent): OverlayLayer["kind"] | "" {
  if (event.type === "taint_changed") return "taint";
  if (event.type === "approval_needed") return "approval";
  if (event.type === "conflict") return "conflict";
  if (event.type === "step_done") return "squad";
  if (event.type === "state_change") return "eye";
  return "";
}

export const EMPTY_OVERLAY: OverlaySnapshot = {
  layers: [],
  eye: { blink: false, widen: false, red: false },
  hint: "",
  taint: null,
  squadTick: 0,
};
