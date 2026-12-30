"use client";

import { PanelBoard } from "@/components/studio/panel-board";
import { StudioDataProvider, useStudioData } from "@/components/studio/studio-data";

function PanelsInner() {
  const { triples, error } = useStudioData();
  if (error) return <p className="text-sm text-red-600">{error}</p>;
  return <PanelBoard triples={triples} />;
}

export default function StudioPanelsPage() {
  return (
    <StudioDataProvider>
      <PanelsInner />
    </StudioDataProvider>
  );
}
