"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

export function SceneWipe() {
  const pathname = usePathname();
  const [kind, setKind] = useState<"none" | "speed" | "fog" | "spiral">("none");

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const next = pathname.startsWith("/academy") ? "spiral" : pathname.startsWith("/game") || pathname.startsWith("/souls") ? "fog" : "speed";
    const frame = window.requestAnimationFrame(() => setKind(next));
    const timer = window.setTimeout(() => setKind("none"), next === "spiral" ? 900 : 500);
    return () => {
      window.cancelAnimationFrame(frame);
      window.clearTimeout(timer);
    };
  }, [pathname]);

  if (kind === "none") return null;
  return <div className={`scene-wipe scene-wipe-${kind}`} data-testid="scene-wipe" aria-hidden />;
}
