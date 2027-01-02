"use client";

import { useEffect, useState } from "react";

import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";

type MeshProps = {
  colors: string[];
  speed?: number;
  className?: string;
};

export function MeshBackdrop({ colors, speed = 0.18, className }: MeshProps) {
  const [Shader, setShader] = useState<null | typeof import("@paper-design/shaders-react").MeshGradient>(null);
  const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  useEffect(() => {
    let cancelled = false;
    if (!webglAvailable()) return;
    import("@paper-design/shaders-react")
      .then((mod) => {
        if (!cancelled) setShader(() => mod.MeshGradient);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  if (!Shader) {
    return (
      <div
        aria-hidden
        className={className}
        style={{
          background: `radial-gradient(circle at 20% 20%, ${colors[0]}, transparent 42%), radial-gradient(circle at 80% 30%, ${colors[1] || colors[0]}, transparent 46%), ${colors[2] || "#0f172a"}`,
        }}
      />
    );
  }

  return (
    <WebGLBoundary
      fallback={
        <div
          aria-hidden
          className={className}
          style={{
            background: `radial-gradient(circle at 20% 20%, ${colors[0]}, transparent 42%), radial-gradient(circle at 80% 30%, ${colors[1] || colors[0]}, transparent 46%), ${colors[2] || "#0f172a"}`,
          }}
        />
      }
    >
      <div aria-hidden className={className}>
        <Shader colors={colors} speed={reduce ? 0 : speed} distortion={0.7} swirl={0.25} style={{ width: "100%", height: "100%" }} />
      </div>
    </WebGLBoundary>
  );
}
