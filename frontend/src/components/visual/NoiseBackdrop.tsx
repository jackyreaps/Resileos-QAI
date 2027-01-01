"use client";

import { useEffect, useState } from "react";

export function NoiseBackdrop({ className = "" }: { className?: string }) {
  const [Shader, setShader] = useState<null | typeof import("@paper-design/shaders-react").NeuroNoise>(null);

  useEffect(() => {
    let cancelled = false;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    import("@paper-design/shaders-react")
      .then((mod) => {
        if (!cancelled) setShader(() => mod.NeuroNoise);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  if (!Shader) return <div aria-hidden className={`bg-[#0b1220] ${className}`} />;
  return (
    <div aria-hidden className={className}>
      <Shader style={{ width: "100%", height: "100%" }} />
    </div>
  );
}
