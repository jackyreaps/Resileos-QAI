"use client";

import { useEffect, useRef } from "react";

const GLYPHS = " .:-=+*#%@";

export function GradientAscii({ className = "" }: { className?: string }) {
  const ref = useRef<HTMLPreElement>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    const draw = (time: number) => {
      const cols = 48;
      const rows = 8;
      let out = "";
      for (let y = 0; y < rows; y += 1) {
        for (let x = 0; x < cols; x += 1) {
          const wave = Math.sin(x * 0.22 + time * 0.0016) + Math.cos(y * 0.4 + time * 0.001);
          const index = Math.max(0, Math.min(GLYPHS.length - 1, Math.floor(((wave + 2) / 4) * GLYPHS.length)));
          out += GLYPHS[index];
        }
        out += "\n";
      }
      node.textContent = out;
      if (!reduce) raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, []);

  return <pre ref={ref} aria-hidden className={`overflow-hidden font-mono text-[10px] leading-3 text-cyan-200/80 ${className}`} />;
}
