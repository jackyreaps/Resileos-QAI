"use client";

import { useEffect, useState } from "react";

import { readDimension, type ViewDimension } from "@/lib/dimension";

export function ExtrudeStage({
  flat,
  depth,
}: {
  flat: React.ReactNode;
  depth: React.ReactNode;
}) {
  const [mode, setMode] = useState<ViewDimension>("2d");
  const [phase, setPhase] = useState<"idle" | "extrude" | "collapse">("idle");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setMode(readDimension()));
    const onChange = (event: Event) => {
      const next = (event as CustomEvent<ViewDimension>).detail;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      setPhase(reduce ? "idle" : next === "3d" ? "extrude" : "collapse");
      setMode(next);
      window.setTimeout(() => setPhase("idle"), reduce ? 0 : 1500);
    };
    window.addEventListener("resileos:dimension", onChange);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resileos:dimension", onChange);
    };
  }, []);

  return (
    <div
      className={`extrude-stage ${phase === "extrude" ? "is-extruding" : ""} ${phase === "collapse" ? "is-collapsing" : ""} ${mode === "3d" ? "is-3d" : "is-2d"}`}
      data-dimension={mode}
      data-testid="extrude-stage"
    >
      <div className="extrude-flat">{flat}</div>
      <div className="extrude-depth">{depth}</div>
    </div>
  );
}
