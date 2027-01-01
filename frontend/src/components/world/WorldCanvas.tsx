"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";

import { Tide } from "@/components/caustic/Tide";
import { webglAvailable } from "@/components/visual/WebGLBoundary";

const WorldViewer3D = dynamic(() => import("@/components/world/WorldViewer3D").then((mod) => mod.WorldViewer3D), { ssr: false });

type Node = { id: string; x: number; y: number; color: string; label: string };

const SEED: Node[] = [
  { id: "gate", x: 18, y: 62, color: "#38bdf8", label: "Gate" },
  { id: "path", x: 42, y: 48, color: "#a78bfa", label: "Path" },
  { id: "well", x: 68, y: 58, color: "#f59e0b", label: "Well" },
  { id: "tree", x: 80, y: 32, color: "#34d399", label: "Tree" },
];

export function WorldCanvas({ soulName }: { soulName: string }) {
  const [picked, setPicked] = useState("path");
  const [high, setHigh] = useState(false);
  const nodes = useMemo(() => SEED, []);
  const current = nodes.find((node) => node.id === picked) || nodes[0];

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const quality = document.documentElement.dataset.quality;
      setHigh(quality === "high" && webglAvailable() && !window.matchMedia("(max-width: 767px)").matches);
    });
    return () => window.cancelAnimationFrame(frame);
  }, []);

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        {soulName} can look around this sample world. The picture is painted here from stored places. A native 3D bake is a later export step.
      </p>
      {high ? (
        <WorldViewer3D />
      ) : (
        <div className="relative h-72 overflow-hidden rounded-3xl border border-border bg-[#0f172a]">
          <Tide className="absolute inset-0 h-full w-full opacity-70" />
          <div className="absolute inset-x-0 bottom-0 h-24 bg-[#14532d]" />
          {nodes.map((node) => (
            <button
              key={node.id}
              type="button"
              onClick={() => setPicked(node.id)}
              className="absolute h-10 w-10 -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/30"
              style={{ left: `${node.x}%`, top: `${node.y}%`, background: node.color }}
              aria-label={node.label}
            />
          ))}
        </div>
      )}
      <p className="text-sm">
        You are looking at <strong>{current.label}</strong>.
      </p>
    </div>
  );
}
