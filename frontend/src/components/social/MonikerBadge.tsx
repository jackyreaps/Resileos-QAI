"use client";

import type { Moniker } from "@/lib/social";

export function MonikerBadge({
  moniker,
  appearance,
}: {
  moniker?: Partial<Moniker> | null;
  appearance?: { id?: string; alias?: string; as?: string; tier?: string; legion?: string | null };
}) {
  const mode = appearance?.as || moniker?.share_individual || "alias";
  const label =
    mode === "anonymous" || mode === "anon"
      ? appearance?.id || moniker?.moniker_id || "Hidden creator"
      : appearance?.alias || moniker?.display_alias || moniker?.alias || "Creator";
  const legion = appearance?.legion || moniker?.legion;
  const crests = moniker?.crest_count || 0;
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs">
      <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-[10px] text-primary-foreground">
        {String(label).slice(0, 1).toUpperCase()}
      </span>
      <span className="font-medium">{label}</span>
      {legion ? <span className="text-muted-foreground">{String(legion)} circle</span> : null}
      {crests ? <span className="text-muted-foreground">{crests} marks</span> : null}
    </span>
  );
}
