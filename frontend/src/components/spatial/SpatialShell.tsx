"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { ZoomHud } from "@/components/spatial/ZoomHud";
import { MeshBackdrop } from "@/components/visual/MeshBackdrop";
import { applySpatialAudio } from "@/lib/speech/audio-graph";
import { stopSpeaking } from "@/lib/speech/tts";
import { bindSpatialGestures } from "@/lib/spatial/gestures";
import { hrefForLevel, placeFromPath, siblingHrefs } from "@/lib/spatial/routes";
import { useSpatial } from "@/lib/spatial/store";
import { listSouls } from "@/lib/souls";
import { zoomNoted } from "@/lib/overlay/bus";

export function SpatialShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const host = useRef<HTMLDivElement>(null);
  const soulIds = useRef<string[]>([]);
  const setLevel = useSpatial((state) => state.setLevel);
  const setSoul = useSpatial((state) => state.setSoul);
  const setProject = useSpatial((state) => state.setProject);
  const setTool = useSpatial((state) => state.setTool);
  const level = useSpatial((state) => state.level);

  useEffect(() => {
    const place = placeFromPath(pathname);
    setLevel(place.level);
    setProject(place.projectId);
    if (place.soulId) setSoul(place.soulId);
    if (place.tool) setTool(place.tool);
    applySpatialAudio(place.level);
    zoomNoted(place.level);
    if (place.level < 3) stopSpeaking();
  }, [pathname, setLevel, setProject, setSoul, setTool]);

  useEffect(() => {
    listSouls().then(({ souls }) => {
      soulIds.current = souls.map((soul) => soul.soul_id);
    });
  }, []);

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    const place = () => placeFromPath(pathname);
    const goLevel = (next: number) => {
      const current = place();
      router.push(hrefForLevel(Math.max(0, Math.min(5, next)) as 0 | 1 | 2 | 3 | 4 | 5, current));
    };
    const unbind = bindSpatialGestures(node, {
      onZoom: (dir) => goLevel(place().level + (dir === "in" ? 1 : -1)),
      onDoubleTap: () => goLevel(place().level - 2),
      onSwipe: (dir) => {
        if (dir === "down") {
          goLevel(place().level - 1);
          return;
        }
        const hrefs = siblingHrefs(place(), soulIds.current);
        if (!hrefs.length) return;
        const index = Math.max(0, hrefs.indexOf(pathname));
        const next = dir === "left" ? (index + 1) % hrefs.length : (index - 1 + hrefs.length) % hrefs.length;
        router.push(hrefs[next]);
      },
    });

    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) return;
      if (event.key === "+" || event.key === "=") goLevel(place().level + 1);
      if (event.key === "-" || event.key === "_") goLevel(place().level - 1);
      if (event.key === "Escape") goLevel(place().level - 1);
      if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
        const hrefs = siblingHrefs(place(), soulIds.current);
        if (!hrefs.length) return;
        const index = Math.max(0, hrefs.indexOf(pathname));
        const next = event.key === "ArrowRight" ? (index + 1) % hrefs.length : (index - 1 + hrefs.length) % hrefs.length;
        router.push(hrefs[next]);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => {
      unbind();
      window.removeEventListener("keydown", onKey);
    };
  }, [pathname, router]);

  return (
    <div ref={host} className="relative min-h-[calc(100vh-3.5rem)] overflow-x-hidden">
      <MeshBackdrop
        colors={level >= 3 ? ["#1e1b4b", "#312e81", "#0f172a"] : ["#dbeafe", "#e0e7ff", "#f8fafc"]}
        className="pointer-events-none absolute inset-0 opacity-70"
      />
      <div className="relative z-10">
        <ZoomHud />
        {children}
      </div>
    </div>
  );
}
