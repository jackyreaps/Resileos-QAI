"use client";

import { AgentEye } from "@/components/characters/AgentEye";

export function AgentStrip({
  name,
  taint,
  blink,
  widen,
  red,
}: {
  name: string;
  taint?: string | null;
  blink?: boolean;
  widen?: boolean;
  red?: boolean;
}) {
  return (
    <div
      className="flex items-center gap-2 rounded-full border border-border bg-card px-3"
      style={{ height: 32 }}
    >
      <AgentEye blink={blink} widen={widen} red={red} />
      <span className="truncate text-xs font-medium">{name}</span>
      {taint ? (
        <span className="ml-auto rounded-full bg-amber-100 px-2 py-0.5 text-[10px] text-amber-800" style={{ zIndex: 5 }}>
          {taint}
        </span>
      ) : null}
    </div>
  );
}
