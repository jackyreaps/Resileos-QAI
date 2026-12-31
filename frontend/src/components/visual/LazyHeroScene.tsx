"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";

import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";

const HeroScene = dynamic(() => import("@/components/visual/HeroScene").then((mod) => mod.HeroScene), {
  ssr: false,
  loading: () => <div className="h-56 w-full rounded-3xl bg-white/5 sm:h-72" />,
});

function Fallback() {
  return <div className="h-24 rounded-3xl border border-white/10 bg-white/5 sm:h-32" aria-hidden="true" />;
}

export function LazyHeroScene() {
  const [show, setShow] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const narrow = window.matchMedia("(max-width: 767px)").matches;
    if (reduce || narrow || !webglAvailable()) return;
    const frame = window.requestAnimationFrame(() => setShow(true));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  if (!show) return <Fallback />;
  return (
    <WebGLBoundary fallback={<Fallback />}>
      <HeroScene />
    </WebGLBoundary>
  );
}
