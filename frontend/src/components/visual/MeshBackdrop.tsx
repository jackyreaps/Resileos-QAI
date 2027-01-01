"use client";

import { useEffect, useRef, useState } from "react";

import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";

type MeshProps = {
  colors: string[];
  speed?: number;
  className?: string;
  variant?: "mesh" | "liquid" | "aurora";
};

export function MeshBackdrop({ colors, speed = 0.18, className, variant = "mesh" }: MeshProps) {
  const host = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  const [Shader, setShader] = useState<null | typeof import("@paper-design/shaders-react").MeshGradient>(null);
  const [Liquid, setLiquid] = useState<null | typeof import("@paper-design/shaders-react").LiquidMetal>(null);
  const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.05 });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (!webglAvailable()) return;
    import("@paper-design/shaders-react")
      .then((mod) => {
        if (cancelled) return;
        setShader(() => mod.MeshGradient);
        setLiquid(() => mod.LiquidMetal);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  const fallback = (
    <div
      aria-hidden
      className={className}
      style={{
        background: `radial-gradient(circle at 20% 20%, ${colors[0]}, transparent 42%), radial-gradient(circle at 80% 30%, ${colors[1] || colors[0]}, transparent 46%), ${colors[2] || "#0f172a"}`,
      }}
    />
  );

  if (!visible || !Shader) {
    return (
      <div ref={host} className={className}>
        {fallback}
      </div>
    );
  }

  return (
    <div ref={host} className={className}>
      <WebGLBoundary fallback={fallback}>
        <div aria-hidden className="h-full w-full">
          {variant === "liquid" && Liquid ? (
            <Liquid style={{ width: "100%", height: "100%" }} />
          ) : (
            <Shader colors={colors} speed={reduce || !visible ? 0 : speed} distortion={0.7} swirl={0.25} style={{ width: "100%", height: "100%" }} />
          )}
        </div>
      </WebGLBoundary>
    </div>
  );
}
