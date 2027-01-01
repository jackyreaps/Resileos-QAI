"use client";

import dynamic from "next/dynamic";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { LiveAppWindow } from "@/components/spatial/LiveAppWindow";
import { SpatialCanvas } from "@/components/spatial/SpatialCanvas";
import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";
import { playZone, setAmbientMuted, ambientMuted, zoneForPath } from "@/lib/audio/ambient";
import { api } from "@/lib/api";
import { listMiniWindows } from "@/lib/spatial/mini-windows";
import { resolveQuality, saveQuality, type QualityPreset } from "@/lib/quality";
import { unlockCodex } from "@/lib/progress/codex";
import type { WorldPlace } from "@/components/world/LivingScene";

const LivingScene = dynamic(() => import("@/components/world/LivingScene").then((mod) => mod.LivingScene), {
  ssr: false,
  loading: () => <div className="h-[min(78vh,760px)] rounded-[2rem] bg-[#0b1220]" />,
});

const COLORS = ["#38bdf8", "#a78bfa", "#f472b6", "#34d399", "#fbbf24", "#fb7185", "#818cf8"];

export function LivingHub() {
  const router = useRouter();
  const params = useSearchParams();
  const windows = useMemo(() => listMiniWindows(), []);
  const [focusId, setFocusId] = useState(params.get("focus") || "app:chat");
  const [quality, setQuality] = useState<QualityPreset>("medium");
  const [muted, setMuted] = useState(true);
  const [hour, setHour] = useState(12);
  const [mood, setMood] = useState(0.3);
  const [webgl, setWebgl] = useState(true);

  const places = useMemo<WorldPlace[]>(
    () =>
      windows.map((row, index) => {
        const angle = (index / Math.max(windows.length, 1)) * Math.PI * 2;
        return {
          id: row.id,
          label: row.label,
          x: Math.cos(angle) * 7.2,
          z: Math.sin(angle) * 7.2,
          color: COLORS[index % COLORS.length],
        };
      }),
    [windows],
  );

  const focus = windows.find((row) => row.id === focusId) || windows[0];

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setQuality(resolveQuality());
      setHour(new Date().getHours());
      setWebgl(webglAvailable());
      setMuted(ambientMuted());
    });
    api<{ plain_english?: string; patterns?: unknown[] }>("/api/social/consensus?hub_id=studio")
      .then((payload) => setMood(Math.min(1, (payload.patterns || []).length / 6)))
      .catch(() => setMood(0.25));
    let lastPad = 0;
    const onPad = (event: Event) => {
      const detail = (event as CustomEvent<{ actions?: string[]; x?: number }>).detail;
      if (!detail) return;
      const now = Date.now();
      if (now - lastPad < 280) return;
      if (detail.actions?.includes("left") || (detail.x || 0) < -0.6) {
        lastPad = now;
        cycle(-1);
      }
      if (detail.actions?.includes("right") || (detail.x || 0) > 0.6) {
        lastPad = now;
        cycle(1);
      }
      if (detail.actions?.includes("confirm") && focus) router.push(focus.href);
    };
    window.addEventListener("resileos:pad", onPad);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resileos:pad", onPad);
    };
    // cycle is recreated each render; pad handling only needs the current focus.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus, router, windows, focusId]);

  function flyTo(id: string) {
    setFocusId(id);
    unlockCodex("place:hub");
    const url = new URL(window.location.href);
    url.searchParams.set("focus", id);
    window.history.pushState({}, "", url.toString());
    const place = windows.find((row) => row.id === id);
    if (place) playZone(zoneForPath(place.href));
  }

  function cycle(step: number) {
    const index = Math.max(0, windows.findIndex((row) => row.id === focusId));
    const next = windows[(index + step + windows.length) % windows.length];
    if (next) flyTo(next.id);
  }

  if (!webgl) {
    return <SpatialCanvas />;
  }

  return (
    <section className="relative overflow-hidden rounded-[2rem] border border-border bg-[#0b1220] text-white" data-testid="living-hub">
      <div className="h-[min(78vh,760px)]">
        <WebGLBoundary fallback={<SpatialCanvas />}>
          <LivingScene places={places} focusId={focus?.id || ""} quality={quality} hour={hour} mood={mood} onPick={flyTo} />
        </WebGLBoundary>
      </div>
      <div className="pointer-events-none absolute inset-x-0 top-0 flex flex-wrap items-start justify-between gap-3 p-4">
        <div className="pointer-events-auto rounded-2xl border border-white/15 bg-slate-950/70 p-3 text-xs">
          <div className="font-medium">Living hub</div>
          <p className="mt-1 text-slate-300">Fly between live rooms. Drag is not required. Click an island or use arrows.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" className="rounded-full bg-white/10 px-2 py-1" onClick={() => cycle(-1)}>
              Previous
            </button>
            <button type="button" className="rounded-full bg-white/10 px-2 py-1" onClick={() => cycle(1)}>
              Next
            </button>
            {focus ? (
              <button type="button" className="rounded-full bg-sky-400/20 px-2 py-1" onClick={() => router.push(focus.href)}>
                Open {focus.label}
              </button>
            ) : null}
          </div>
        </div>
        <div className="pointer-events-auto flex flex-wrap gap-2 text-xs">
          {(["low", "medium", "high"] as QualityPreset[]).map((preset) => (
            <button
              key={preset}
              type="button"
              className={`rounded-full px-2 py-1 ${quality === preset ? "bg-white text-slate-950" : "bg-white/10"}`}
              onClick={() => {
                saveQuality(preset);
                setQuality(preset);
              }}
            >
              {preset}
            </button>
          ))}
          <button
            type="button"
            className="rounded-full bg-white/10 px-2 py-1"
            onClick={() => {
              const next = !muted;
              setAmbientMuted(!next);
              setMuted(next);
              if (!next) playZone("hub");
            }}
          >
            {muted ? "Sound off" : "Sound on"}
          </button>
        </div>
      </div>
      {focus ? (
        <div className="absolute bottom-4 right-4 w-[min(22rem,calc(100%-2rem))]" data-testid="living-window">
          <LiveAppWindow kind={focus.kind} title={focus.label} detail="near" expanded />
        </div>
      ) : null}
    </section>
  );
}
