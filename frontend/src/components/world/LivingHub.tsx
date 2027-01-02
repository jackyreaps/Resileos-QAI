"use client";

import dynamic from "next/dynamic";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { LiveAppWindow } from "@/components/spatial/LiveAppWindow";
import { SpatialCanvas } from "@/components/spatial/SpatialCanvas";
import { WebGLBoundary, webglAvailable } from "@/components/visual/WebGLBoundary";
import { HubSocial2D } from "@/components/world/hub/HubSocial2D";
import { playZone, setAmbientMuted, ambientMuted, zoneForPath } from "@/lib/audio/ambient";
import { playHubSfx } from "@/lib/audio/tone-hub";
import { api } from "@/lib/api";
import { loadCommitment } from "@/lib/commitment";
import { listMiniWindows } from "@/lib/spatial/mini-windows";
import { resolveQuality, saveQuality, type QualityPreset } from "@/lib/quality";
import { unlockCodex } from "@/lib/progress/codex";
import { derivePresence, readParty, type PresenceMarker } from "@/lib/world/presence";
import type { CommonsPost, Moniker } from "@/lib/social";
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
  const [walk, setWalk] = useState(false);
  const [burst, setBurst] = useState("");
  const [markers, setMarkers] = useState<PresenceMarker[]>([]);
  const [follow, setFollow] = useState<[number, number, number] | null>(null);
  const [partyCap, setPartyCap] = useState(1);
  const [emote, setEmote] = useState("");

  const places = useMemo<WorldPlace[]>(
    () =>
      windows.map((row, index) => {
        const angle = (index / Math.max(windows.length, 1)) * Math.PI * 2;
        return {
          id: row.id,
          label: row.label,
          kind: row.kind,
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
      const spot = params.get("spot");
      if (spot) {
        const [x, z] = spot.split(",").map(Number);
        if (Number.isFinite(x) && Number.isFinite(z)) setFollow([x, 0.6, z]);
      }
    });
    Promise.all([
      api<{ posts?: CommonsPost[] }>("/api/social/feed?hub_id=studio").catch(() => ({ posts: [] })),
      api<{ moniker?: Moniker | null }>("/api/social/moniker?hub_id=studio&soul_id=research_fact_audit").catch(() => ({ moniker: null })),
      api<{ souls?: Array<{ soul_id: string; name: string }> }>("/api/souls").catch(() => ({ souls: [] })),
      api<{ signed_in?: boolean }>("/api/session/me").catch(() => ({ signed_in: false })),
      api<{ patterns?: unknown[] }>("/api/social/consensus?hub_id=studio").catch(() => ({ patterns: [] })),
      loadCommitment(),
    ]).then(([feed, moniker, souls, session, consensus, commitment]) => {
      setMood(Math.min(1, (consensus.patterns || []).length / 6));
      setPartyCap(commitment?.limits.max_party || 1);
      setMarkers(
        derivePresence({
          posts: feed.posts,
          souls: souls.souls,
          party: readParty(),
          moniker: moniker.moniker,
          signedIn: Boolean(session.signed_in),
        }),
      );
    });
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
  }, [focus, router, windows, focusId, params]);

  function shareLink() {
    const url = new URL(window.location.href);
    url.searchParams.set("focus", focusId);
    const place = places.find((row) => row.id === focusId);
    if (place) url.searchParams.set("spot", `${place.x.toFixed(2)},${place.z.toFixed(2)}`);
    void navigator.clipboard?.writeText(url.toString());
    window.history.replaceState({}, "", url.toString());
  }

  function flyTo(id: string) {
    setFocusId(id);
    setFollow(null);
    unlockCodex("place:hub");
    const url = new URL(window.location.href);
    url.searchParams.set("focus", id);
    window.history.pushState({}, "", url.toString());
    const place = windows.find((row) => row.id === id);
    if (place) playZone(zoneForPath(place.href));
    setBurst(`fly-${id}-${Date.now()}`);
    void playHubSfx("reveal");
  }

  function cycle(step: number) {
    const index = Math.max(0, windows.findIndex((row) => row.id === focusId));
    const next = windows[(index + step + windows.length) % windows.length];
    if (next) flyTo(next.id);
  }

  async function react(kind: string) {
    setEmote(kind);
    setBurst(`${kind}-${Date.now()}`);
    void playHubSfx(kind === "fail" ? "fail" : "joke");
    try {
      await api("/api/social/post", {
        method: "POST",
        body: JSON.stringify({
          hub_id: "studio",
          soul_id: "research_fact_audit",
          asset_type: "visual",
          asset_ref: "hub-emote",
          caption: kind,
        }),
      });
    } catch {
      /* signed-out visitors still see the local emote */
    }
  }

  if (!webgl || quality === "low") {
    return (
      <div className="relative" data-testid="living-hub">
        <SpatialCanvas />
        <HubSocial2D markers={markers} onFollow={(marker) => setFollow([marker.x, 0.6, marker.z])} />
      </div>
    );
  }

  return (
    <section className="relative overflow-hidden rounded-[2rem] border border-border bg-[#0b1220] text-white" data-testid="living-hub">
      <div className="h-[min(78vh,760px)]">
        <WebGLBoundary
          fallback={
            <div className="relative">
              <SpatialCanvas />
              <HubSocial2D markers={markers} />
            </div>
          }
        >
          <LivingScene
            places={places}
            focusId={focus?.id || ""}
            quality={quality}
            hour={hour}
            mood={mood}
            onPick={flyTo}
            markers={markers}
            walk={walk}
            burst={burst}
            follow={follow}
            onFollow={(marker) => setFollow([marker.x, 0.6, marker.z])}
          />
        </WebGLBoundary>
      </div>
      <div className="pointer-events-none absolute inset-x-0 top-0 flex flex-wrap items-start justify-between gap-3 p-4">
        <div className="pointer-events-auto rounded-2xl border border-white/15 bg-slate-950/70 p-3 text-xs">
          <div className="font-medium">Living hub</div>
          <p className="mt-1 text-slate-300">Fly between live rooms, walk as your Soul, or follow a glowing marker.</p>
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
            <button type="button" className="rounded-full bg-white/10 px-2 py-1" onClick={() => setWalk((value) => !value)}>
              {walk ? "Stop walking" : "Walk the hub"}
            </button>
            <button type="button" className="rounded-full bg-white/10 px-2 py-1" onClick={shareLink} data-testid="hub-share-link">
              Copy spot link
            </button>
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {["wave", "spark", "check"].map((kind) => (
              <button key={kind} type="button" className="rounded-full bg-white/10 px-2 py-1" onClick={() => void react(kind)}>
                {kind}
              </button>
            ))}
            {emote ? <span className="text-slate-300">You reacted: {emote}</span> : null}
          </div>
          <p className="mt-2 text-slate-400">Party slots on this plan: {partyCap}. Commons looks float near the east islands.</p>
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
      {walk ? (
        <div
          className="absolute bottom-6 left-6 h-24 w-24 rounded-full border border-white/20 bg-white/10"
          data-testid="hub-joystick"
          onPointerMove={(event) => {
            if (event.buttons !== 1) return;
            const box = event.currentTarget.getBoundingClientRect();
            const x = ((event.clientX - box.left) / box.width) * 2 - 1;
            const y = ((event.clientY - box.top) / box.height) * 2 - 1;
            window.dispatchEvent(new CustomEvent("resileos:stick", { detail: { x, y } }));
          }}
        />
      ) : null}
      {focus ? (
        <div className="absolute bottom-4 right-4 w-[min(22rem,calc(100%-2rem))]" data-testid="living-window">
          <LiveAppWindow kind={focus.kind} title={focus.label} detail="near" expanded />
        </div>
      ) : null}
    </section>
  );
}
