"use client";

import { StudioDataProvider, useStudioData } from "@/components/studio/studio-data";

function InspectorInner() {
  const { triples } = useStudioData();
  return (
    <aside className="rounded-2xl border border-border bg-card p-4">
      <h2 className="text-sm font-medium">Inspector</h2>
      <p className="mt-2 text-xs text-muted-foreground">{triples.length ? `${triples.length} visible facts` : "No facts loaded yet."}</p>
    </aside>
  );
}

export default function StudioInspectorPage() {
  return (
    <StudioDataProvider>
      <InspectorInner />
    </StudioDataProvider>
  );
}
