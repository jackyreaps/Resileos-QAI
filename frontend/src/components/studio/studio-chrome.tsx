"use client";

import { usePathname } from "next/navigation";

import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";
import { ChironTrialHudBanner } from "@/components/chiron/ChironTrialHudBanner";
import { VisualRigPanel } from "@/components/studio/VisualRigPanel";

export function StudioChrome({
  children,
  sidebar,
  panels,
  inspector,
}: {
  children: React.ReactNode;
  sidebar: React.ReactNode;
  panels: React.ReactNode;
  inspector: React.ReactNode;
}) {
  const pathname = usePathname() || "";
  const cinema = pathname.startsWith("/studio/cinema");
  return (
    <div>
      <ChironTrialHudBanner surface="studio" />
      {cinema ? (
        <div className="mx-auto max-w-6xl px-4 py-6">{children}</div>
      ) : (
        <div className="mx-auto grid min-h-[calc(100vh-3.5rem)] max-w-7xl gap-4 px-4 py-6 lg:grid-cols-[16rem_minmax(0,1fr)_18rem]">
          <div>{sidebar}</div>
          <div className="space-y-4">
            {children}
            <VisualRigPanel />
            <AcademyKonvaLayers />
            {panels}
          </div>
          <div>{inspector}</div>
        </div>
      )}
    </div>
  );
}
