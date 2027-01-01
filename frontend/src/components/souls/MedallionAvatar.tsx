"use client";

import { MeshBackdrop } from "@/components/visual/MeshBackdrop";

export type MedallionState = "idle" | "listening" | "speaking" | "thinking";

const COLORS: Record<MedallionState, string[]> = {
  idle: ["#1E293B", "#334155", "#0F172A"],
  listening: ["#38BDF8", "#7C3AED", "#0F172A"],
  speaking: ["#7C3AED", "#F59E0B", "#0F172A"],
  thinking: ["#22D3EE", "#6366F1", "#0F172A"],
};

export function MedallionAvatar({
  state,
  micLevel,
  size = 120,
  label,
  onTap,
}: {
  state: MedallionState;
  micLevel: number;
  size?: number;
  label: string;
  onTap?: () => void;
}) {
  const scale = state === "listening" ? 1 + micLevel * 0.15 : state === "speaking" ? 1 + micLevel * 0.1 : 1;
  return (
    <button
      type="button"
      onClick={onTap}
      aria-label={label}
      className="relative overflow-hidden rounded-full border border-slate-700/40 shadow-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      style={{
        width: size,
        height: size,
        transform: `scale(${scale})`,
        transition: "transform 100ms linear",
        background: COLORS[state][2],
        boxShadow: "inset 0 0 18px rgba(255,255,255,0.18), 0 0 0 1px rgba(212,163,89,0.35)",
      }}
    >
      <MeshBackdrop colors={COLORS[state]} speed={state === "thinking" ? 0.8 : 0.22} className="absolute inset-0" />
      <span className="absolute inset-0 rounded-full ring-2 ring-white/20" />
      {state === "speaking" ? <span className="absolute inset-[-8px] animate-ping rounded-full border border-cyan-300/40" /> : null}
      {state === "thinking" ? <span className="absolute inset-2 animate-spin rounded-full border border-dashed border-violet-300/50" /> : null}
    </button>
  );
}
