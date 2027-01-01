"use client";

import { useEffect, useState } from "react";

import { flipDimension, readDimension, type ViewDimension } from "@/lib/dimension";

export function FlipToggle() {
  const [mode, setMode] = useState<ViewDimension>("2d");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setMode(readDimension()));
    const onChange = (event: Event) => setMode((event as CustomEvent<ViewDimension>).detail);
    window.addEventListener("resileos:dimension", onChange);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resileos:dimension", onChange);
    };
  }, []);

  return (
    <button
      type="button"
      data-testid="flip-toggle"
      className="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium"
      onClick={() => setMode(flipDimension())}
      aria-pressed={mode === "3d"}
    >
      {mode === "3d" ? "Flip to 2D" : "Flip to 3D"}
    </button>
  );
}
