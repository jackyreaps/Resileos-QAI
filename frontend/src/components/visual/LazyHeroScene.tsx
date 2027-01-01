"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";

import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";
import { PROJECTS } from "@/lib/spatial/routes";

const HeroScene = dynamic(() => import("@/components/visual/HeroScene").then((mod) => mod.HeroScene), {
  ssr: false,
  loading: () => <div className="h-56 w-full rounded-3xl bg-white/5 sm:h-72" />,
});

function Fallback() {
  return (
    <div className="grid grid-cols-2 gap-2 rounded-3xl border border-white/10 bg-white/5 p-3" aria-label="Room map">
      {PROJECTS.slice(0, 6).map((place) => (
        <Link key={place.id} href={place.href} className="rounded-xl bg-white/10 px-3 py-2 text-xs text-white">
          {place.name}
        </Link>
      ))}
    </div>
  );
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
