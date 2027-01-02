"use client";

import { useEffect, useState } from "react";

import { AgentEye } from "@/components/characters/AgentEye";
import { LiquidSurface } from "@/components/visual/LiquidSurface";
import { subscribeOverlay } from "@/lib/overlay/bus";
import {
  EMPTY_OVERLAY,
  clearEyeAlert,
  dismissToast,
  reduceOverlay,
  speakKokoroHint,
  type OverlaySnapshot,
} from "@/lib/overlay/manager";

export function OverlayHost() {
  const [overlay, setOverlay] = useState<OverlaySnapshot>(EMPTY_OVERLAY);

  useEffect(() => {
    return subscribeOverlay((event) => {
      setOverlay((prev) => reduceOverlay(prev, event));
      if (event.hint) speakKokoroHint(event.hint);
      if (event.type === "conflict" || event.type === "abstain" || event.type === "state_change") {
        window.setTimeout(() => setOverlay((prev) => clearEyeAlert(prev)), 1600);
      }
    });
  }, []);

  return (
    <div className="pointer-events-none fixed inset-0 z-[60]">
      <LiquidSurface className="pointer-events-auto absolute right-3 top-28 flex items-center gap-2 rounded-full border border-border px-3 py-1.5 shadow-md">
        <AgentEye blink={overlay.eye.blink} widen={overlay.eye.widen} red={overlay.eye.red} />
        {overlay.hint ? <span className="max-w-[9rem] truncate text-[11px] text-muted-foreground">{overlay.hint}</span> : null}
      </LiquidSurface>
      <div className="pointer-events-auto absolute left-1/2 top-16 flex w-[min(20rem,calc(100vw-1.5rem))] -translate-x-1/2 flex-col gap-2">
        {overlay.toasts.map((toast) => (
          <button
            key={toast.id}
            type="button"
            className="rounded-2xl border border-border bg-card p-3 text-left shadow-lg"
            onClick={() => setOverlay((prev) => dismissToast(prev, toast.id))}
          >
            <div className="text-sm font-medium">{toast.title}</div>
            {toast.detail ? <div className="mt-1 text-xs text-muted-foreground">{toast.detail}</div> : null}
          </button>
        ))}
      </div>
    </div>
  );
}
