"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";

export function HudMeters() {
  const [steps, setSteps] = useState<number | null>(null);
  const [load, setLoad] = useState("calm");

  useEffect(() => {
    api<{ limits?: { state_steps?: number }; remaining?: { state_steps?: number } }>("/api/agents/commitment")
      .then((payload) => setSteps(payload.remaining?.state_steps ?? payload.limits?.state_steps ?? null))
      .catch(() => setSteps(null));
    const start = performance.now();
    const frame = window.requestAnimationFrame(() => {
      setLoad(performance.now() - start > 32 ? "busy" : "calm");
    });
    return () => window.cancelAnimationFrame(frame);
  }, []);

  return (
    <div className="pointer-events-none fixed left-3 top-20 z-30 flex flex-col gap-2" data-testid="hud-meters">
      <div className="hud-bar">Credits · live plan</div>
      <div className="hud-bar">Trial steps · {steps == null ? "—" : steps}</div>
      <div className="hud-bar">Load · {load}</div>
    </div>
  );
}
