"use client";

import { useEffect, useRef } from "react";

export function MathExplainer({ label = "Golden spiral" }: { label?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    const draw = (time: number) => {
      const w = (canvas.width = canvas.clientWidth);
      const h = (canvas.height = 180);
      ctx.clearRect(0, 0, w, h);
      ctx.strokeStyle = "#d4a359";
      ctx.beginPath();
      const tMax = reduce ? 8 : 4 + (time / 400) % 6;
      for (let t = 0; t < tMax; t += 0.05) {
        const r = 4 * Math.exp(0.18 * t);
        const x = w / 2 + Math.cos(t) * r;
        const y = h / 2 + Math.sin(t) * r;
        if (t === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      if (!reduce) raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <figure className="rounded-2xl border border-border bg-card p-3">
      <canvas ref={ref} className="h-44 w-full" />
      <figcaption className="mt-2 text-xs text-muted-foreground">{label}</figcaption>
    </figure>
  );
}
