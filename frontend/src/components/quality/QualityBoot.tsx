"use client";

import { useEffect } from "react";

import { resolveQuality } from "@/lib/quality";
import { unlockCodexForPath } from "@/lib/progress/codex";
import { playZone, zoneForPath } from "@/lib/audio/ambient";

export function QualityBoot() {
  useEffect(() => {
    const apply = () => {
      const preset = resolveQuality();
      document.documentElement.dataset.quality = preset;
      unlockCodexForPath(window.location.pathname);
      playZone(zoneForPath(window.location.pathname));
    };
    apply();
    window.addEventListener("popstate", apply);
    return () => window.removeEventListener("popstate", apply);
  }, []);
  return null;
}
