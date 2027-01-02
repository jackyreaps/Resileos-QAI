export type OverlayEventName =
  | "taint_changed"
  | "approval_needed"
  | "conflict"
  | "step_done"
  | "state_change"
  | "abstain"
  | "gate"
  | "consensus"
  | "learning"
  | "trial"
  | "commons"
  | "zoom";

export type OverlayEvent = {
  type: OverlayEventName;
  agentId?: string;
  taint?: string | null;
  approval?: Record<string, unknown> | null;
  conflict?: boolean;
  step?: Record<string, unknown> | null;
  state?: string;
  hint?: string;
  title?: string;
  detail?: string;
};

type Listener = (event: OverlayEvent) => void;

const listeners = new Set<Listener>();

export function subscribeOverlay(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function emitOverlay(event: OverlayEvent): void {
  listeners.forEach((listener) => listener(event));
}

export function taintChanged(agentId: string, taint: string | null): void {
  emitOverlay({ type: "taint_changed", agentId, taint });
}

export function approvalNeeded(agentId: string, approval: Record<string, unknown>): void {
  emitOverlay({ type: "approval_needed", agentId, approval, hint: "Needs your OK" });
}

export function conflictRaised(agentId: string): void {
  emitOverlay({ type: "conflict", agentId, conflict: true, hint: "Sources disagree" });
}

export function abstainRaised(agentId: string, hint = "Does not know"): void {
  emitOverlay({ type: "abstain", agentId, hint });
}

export function gateRaised(agentId: string, hint = "Waiting on you"): void {
  emitOverlay({ type: "gate", agentId, hint });
}

export function consensusNoted(detail: string): void {
  emitOverlay({ type: "consensus", hint: "Shared pattern", detail });
}

export function learningToast(title: string, detail?: string): void {
  emitOverlay({ type: "learning", title, detail, hint: title });
}

export function trialNoted(title: string): void {
  emitOverlay({ type: "trial", title, hint: title });
}

export function commonsNoted(detail: string): void {
  emitOverlay({ type: "commons", detail, hint: "Commons updated" });
}

export function zoomNoted(level: number): void {
  emitOverlay({ type: "zoom", state: String(level), hint: `Zoom ${level}` });
}

export function stepDone(agentId: string, step: Record<string, unknown>): void {
  emitOverlay({ type: "step_done", agentId, step });
}

export function stateChange(agentId: string, state: string, hint?: string): void {
  emitOverlay({ type: "state_change", agentId, state, hint });
}
