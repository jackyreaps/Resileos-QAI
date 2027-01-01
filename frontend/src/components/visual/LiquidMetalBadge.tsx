"use client";

import { useEffect, useState } from "react";

export function LiquidMetalBadge({ label }: { label: string }) {
  const [Shader, setShader] = useState<null | typeof import("@paper-design/shaders-react").LiquidMetal>(null);

  useEffect(() => {
    let cancelled = false;
    import("@paper-design/shaders-react")
      .then((mod) => {
        if (!cancelled) setShader(() => mod.LiquidMetal);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <span className="relative inline-flex overflow-hidden rounded-full px-3 py-1 text-xs text-white">
      {Shader ? <Shader style={{ position: "absolute", inset: 0 }} /> : <span className="absolute inset-0 bg-gradient-to-r from-slate-500 to-slate-200" />}
      <span className="relative">{label}</span>
    </span>
  );
}
