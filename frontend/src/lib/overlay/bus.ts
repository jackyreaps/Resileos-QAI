export type OverlayEventName =
  | "taint_changed"
  | "approval_needed"
  | "conflict"
  | "step_done"
  | "state_change";

export type OverlayEvent = {
  type: OverlayEventName;
  agentId?: string;
  taint?: string | null;
  approval?: Record<string, unknown> | null;
  conflict?: boolean;
  step?: Record<string, unknown> | null;
  state?: string;
  hint?: string;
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
  emitOverlay({ type: "approval_needed", agentId, approval });
}

export function conflictRaised(agentId: string): void {
  emitOverlay({ type: "conflict", agentId, conflict: true });
}

export function stepDone(agentId: string, step: Record<string, unknown>): void {
  emitOverlay({ type: "step_done", agentId, step });
}

export function stateChange(agentId: string, state: string, hint?: string): void {
  emitOverlay({ type: "state_change", agentId, state, hint });
}
