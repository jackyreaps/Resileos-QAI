"use client";

import { useEffect, useRef } from "react";

type Layer = { id: string; label: string; color: string };

const LAYERS: Layer[] = [
  { id: "backdrop", label: "Scene backdrop", color: "#1e293b" },
  { id: "medallion", label: "Glass-marble medallion", color: "#38bdf8" },
  { id: "pulse", label: "Pulse ring", color: "#f59e0b" },
];

export function AcademyKonvaLayers({ keepCount = 0 }: { keepCount?: number }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    let disposed = false;
    let stage: { destroy: () => void } | null = null;
    void (async () => {
      const Konva = (await import("konva")).default;
      if (disposed || !host.current) return;
      host.current.innerHTML = "";
      const width = host.current.clientWidth || 480;
      const created = new Konva.Stage({ container: host.current, width, height: 220 });
      LAYERS.forEach((layer, index) => {
        const konvaLayer = new Konva.Layer({ name: layer.id });
        konvaLayer.add(
          new Konva.Rect({
            x: 16,
            y: 16 + index * 64,
            width: width - 32,
            height: 52,
            fill: layer.color,
            opacity: keepCount > index ? 0.95 : 0.45,
            cornerRadius: 12,
          }),
        );
        konvaLayer.add(
          new Konva.Text({
            x: 32,
            y: 32 + index * 64,
            text: `${layer.label}${keepCount > index ? " · KEEP" : ""}`,
            fill: "#f8fafc",
            fontSize: 14,
          }),
        );
        created.add(konvaLayer);
      });
      stage = created;
    })();
    return () => {
      disposed = true;
      stage?.destroy();
    };
  }, [keepCount]);

  return (
    <div className="rounded-2xl border border-border bg-card p-3">
      <div className="mb-2 text-xs text-muted-foreground">2d_articulated · Konva layers</div>
      <div ref={host} className="min-h-[220px] w-full" />
    </div>
  );
}
