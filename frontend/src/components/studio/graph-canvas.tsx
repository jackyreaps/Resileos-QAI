"use client";

import { useEffect, useRef } from "react";

type Node = { id: string; label: string };
type Edge = { from: string; to: string; label: string };

export function GraphCanvas({ triples }: { triples: Array<{ subject?: string; relation?: string; obj?: string }> }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const width = canvas.clientWidth || 640;
    const height = 360;
    canvas.width = width * window.devicePixelRatio;
    canvas.height = height * window.devicePixelRatio;
    ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
    ctx.clearRect(0, 0, width, height);

    const nodes = new Map<string, Node>();
    const edges: Edge[] = [];
    for (const row of triples) {
      const from = String(row.subject || "");
      const to = String(row.obj || "");
      if (!from || !to) continue;
      nodes.set(from, { id: from, label: from.replace(/^world:/, "") });
      nodes.set(to, { id: to, label: to.replace(/^world:/, "") });
      edges.push({ from, to, label: String(row.relation || "") });
    }
    const list = [...nodes.values()];
    const positions = new Map<string, { x: number; y: number }>();
    list.forEach((node, index) => {
      const angle = (Math.PI * 2 * index) / Math.max(list.length, 1);
      positions.set(node.id, {
        x: width / 2 + Math.cos(angle) * Math.min(width, height) * 0.32,
        y: height / 2 + Math.sin(angle) * Math.min(width, height) * 0.32,
      });
    });
    ctx.strokeStyle = "#8ab4f8";
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--foreground") || "#111";
    ctx.font = "12px sans-serif";
    for (const edge of edges) {
      const a = positions.get(edge.from);
      const b = positions.get(edge.to);
      if (!a || !b) continue;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo((a.x + b.x) / 2, (a.y + b.y) / 2 - 18, b.x, b.y);
      ctx.stroke();
    }
    for (const node of list) {
      const pos = positions.get(node.id);
      if (!pos) continue;
      ctx.beginPath();
      ctx.fillStyle = "#1a73e8";
      ctx.arc(pos.x, pos.y, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = getComputedStyle(document.body).color;
      ctx.fillText(node.label, pos.x + 10, pos.y + 4);
    }
  }, [triples]);

  return <canvas ref={ref} className="h-[360px] w-full rounded-2xl border border-border bg-card" />;
}
