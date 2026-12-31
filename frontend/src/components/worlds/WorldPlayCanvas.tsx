"use client";

import { useEffect, useRef, useState, type MouseEvent, type TouchEvent } from "react";

import type { ScenePreview } from "@/lib/worlds";

type NodePos = { id: string; label: string; x: number; y: number; color: string };

function layout(preview: ScenePreview | null): NodePos[] {
  if (!preview?.nodes) return [];
  const nodes = Object.values(preview.nodes);
  const cols = Math.min(4, Math.max(1, nodes.length));
  return nodes.map((node, index) => {
    const bake = node.lighting_bake || [0.6, 0.6, 0.7];
    const color = `rgb(${Math.round(bake[0] * 255)}, ${Math.round(bake[1] * 255)}, ${Math.round(bake[2] * 255)})`;
    const col = index % cols;
    const row = Math.floor(index / cols);
    return {
      id: node.node_id,
      label: node.label || node.node_id,
      x: 90 + col * 140,
      y: 80 + row * 100,
      color,
    };
  });
}

export function WorldPlayCanvas({
  preview,
  visited,
  onVisit,
}: {
  preview: ScenePreview | null;
  visited: string[];
  onVisit: (location: string) => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [hover, setHover] = useState("");
  const nodes = layout(preview);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const width = canvas.width;
    const height = canvas.height;
    ctx.fillStyle = "#0b1220";
    ctx.fillRect(0, 0, width, height);

    const heights = preview?.terrain?.heights || [];
    ctx.beginPath();
    ctx.moveTo(0, height);
    heights.forEach((value, index) => {
      const x = (index / Math.max(1, heights.length - 1)) * width;
      ctx.lineTo(x, height - 24 - Math.abs(value) * 2.4);
    });
    ctx.lineTo(width, height);
    ctx.closePath();
    ctx.fillStyle = "#16324f";
    ctx.fill();

    (preview?.edges || []).forEach((edge) => {
      const from = nodes.find((node) => node.id === edge.from);
      const to = nodes.find((node) => node.id === edge.to);
      if (!from || !to) return;
      ctx.strokeStyle = "rgba(148, 163, 184, 0.7)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(from.x, from.y);
      ctx.lineTo(to.x, to.y);
      ctx.stroke();
    });

    nodes.forEach((node) => {
      const slug = node.id.split(":")[1] || node.id;
      const seen = visited.includes(slug) || visited.includes(node.label.replace(/ /g, "_"));
      ctx.beginPath();
      ctx.fillStyle = seen ? "#34d399" : node.color;
      ctx.arc(node.x, node.y, hover === node.id ? 14 : 11, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "12px Inter, sans-serif";
      ctx.fillText(node.label, node.x + 16, node.y + 4);
    });
  }, [hover, nodes, preview, visited]);

  function hit(event: MouseEvent<HTMLCanvasElement> | TouchEvent<HTMLCanvasElement>) {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const point = "touches" in event ? event.changedTouches[0] || event.touches[0] : event;
    const x = ((point.clientX - rect.left) / rect.width) * canvas.width;
    const y = ((point.clientY - rect.top) / rect.height) * canvas.height;
    return nodes.find((node) => (node.x - x) ** 2 + (node.y - y) ** 2 <= 18 ** 2) || null;
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-[#0b1220]">
      <canvas
        ref={canvasRef}
        width={640}
        height={360}
        className="h-auto w-full touch-manipulation"
        onMouseMove={(event) => setHover(hit(event)?.id || "")}
        onMouseLeave={() => setHover("")}
        onClick={(event) => {
          const node = hit(event);
          if (node) onVisit(node.id.split(":")[1] || node.label);
        }}
        onTouchEnd={(event) => {
          const node = hit(event);
          if (node) onVisit(node.id.split(":")[1] || node.label);
        }}
      />
      <p className="px-3 py-2 text-xs text-slate-300">Tap a lit place to visit it. Paths come from the world navmesh.</p>
    </div>
  );
}
