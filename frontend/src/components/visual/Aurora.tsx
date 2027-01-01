"use client";

import { useEffect, useState } from "react";

import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";

export function Aurora({ className = "" }: { className?: string }) {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const narrow = window.matchMedia("(max-width: 767px)").matches;
    if (reduce || narrow || !webglAvailable()) return;
    const frame = window.requestAnimationFrame(() => setReady(true));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  return (
    <WebGLBoundary fallback={<div aria-hidden className={`aurora-fallback ${className}`} />}>
      <div aria-hidden className={`${ready ? "aurora-live" : "aurora-fallback"} ${className}`} />
    </WebGLBoundary>
  );
}
