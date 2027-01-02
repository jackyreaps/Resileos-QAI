"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { LiveAppWindow, type LiveKind } from "@/components/spatial/LiveAppWindow";
import { api, sessionUrl } from "@/lib/api";
import { listSouls, type SoulRecord } from "@/lib/souls";
import { subscribeOverlay } from "@/lib/overlay/bus";
import { listMiniWindows } from "@/lib/spatial/mini-windows";

type Node = {
  id: string;
  label: string;
  kind: LiveKind;
  href: string;
  x: number;
  y: number;
};

type Link = { from: string; to: string };

const CAMERA_KEY = "resileos.spatial.camera";

export function SpatialCanvas() {
  const router = useRouter();
  const params = useSearchParams();
  const [souls, setSouls] = useState<SoulRecord[]>([]);
  const [hubs, setHubs] = useState<Array<{ id: string; title: string }>>([]);
  const [camera, setCamera] = useState({ x: 0, y: 0, scale: 0.72 });
  const [pulse, setPulse] = useState("");
  const [expanded, setExpanded] = useState<string>("");
  const [offsets, setOffsets] = useState<Record<string, { x: number; y: number }>>({});
  const drag = useRef({ active: false, x: 0, y: 0, vx: 0, vy: 0 });
  const windowDrag = useRef<{ id: string; x: number; y: number } | null>(null);
  const cameraRef = useRef(camera);

  useEffect(() => {
    cameraRef.current = camera;
  }, [camera]);

  useEffect(() => {
    listSouls().then((payload) => setSouls(payload.souls));
    api<{ templates?: Array<{ id: string; title: string }> }>(sessionUrl("demo/templates"))
      .then((data) => setHubs(data.templates || []))
      .catch(() => setHubs([]));
    const focus = params.get("focus");
    const frame = window.requestAnimationFrame(() => {
      if (focus) setExpanded(focus);
      try {
        const saved = JSON.parse(window.localStorage.getItem(CAMERA_KEY) || "null") as { x: number; y: number; scale: number } | null;
        if (saved && !focus) setCamera(saved);
      } catch {
        /* ignore */
      }
    });
    const onPop = () => {
      const next = new URLSearchParams(window.location.search).get("focus") || "";
      setExpanded(next);
    };
    window.addEventListener("popstate", onPop);
    const unsub = subscribeOverlay((event) => {
      setPulse(event.hint || event.title || event.type);
      window.setTimeout(() => setPulse(""), 1600);
    });
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("popstate", onPop);
      unsub();
    };
  }, [params]);

  const nodes = useMemo<Node[]>(() => {
    const soulNodes = souls.map((soul, index) => ({
      id: `soul:${soul.soul_id}`,
      label: soul.name,
      kind: "souls" as const,
      href: `/souls/${soul.soul_id}`,
      x: -40 + index * 180,
      y: -280,
    }));
    const hubNodes = hubs.map((hub, index) => ({
      id: `hub:${hub.id}`,
      label: hub.title,
      kind: "hubs" as const,
      href: "/hubs",
      x: -220 + index * 160,
      y: 300,
    }));
    return [
      { id: "world:demo", label: "Sample world", kind: "world", href: "/chat", x: 0, y: 0 },
      ...listMiniWindows(),
      ...soulNodes,
      ...hubNodes,
    ];
  }, [souls, hubs]);

  const links = useMemo<Link[]>(() => {
    const rows: Link[] = listMiniWindows().map((node) => ({ from: "world:demo", to: node.id }));
    nodes.filter((node) => node.id.startsWith("soul:")).forEach((node) => rows.push({ from: "app:characters", to: node.id }));
    nodes.filter((node) => node.id.startsWith("hub:")).forEach((node) => rows.push({ from: "app:hubs", to: node.id }));
    rows.push({ from: "app:academy", to: "app:crawler" });
    rows.push({ from: "app:academy", to: "app:guilds" });
    rows.push({ from: "app:studio", to: "app:video" });
    rows.push({ from: "app:chat", to: "app:improve" });
    rows.push({ from: "app:hubs", to: "app:social" });
    return rows;
  }, [nodes]);

  useEffect(() => {
    let raf = 0;
    const tick = () => {
      const state = drag.current;
      if (!state.active && (Math.abs(state.vx) > 0.05 || Math.abs(state.vy) > 0.05)) {
        setCamera((prev) => ({ ...prev, x: prev.x + state.vx, y: prev.y + state.vy }));
        state.vx *= 0.92;
        state.vy *= 0.92;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  function flyTo(node: Node) {
    setExpanded(node.id);
    const url = new URL(window.location.href);
    url.searchParams.set("focus", node.id);
    window.history.pushState({}, "", url.toString());
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const target = { x: -node.x, y: -node.y, scale: 1.05 };
    if (reduce) {
      setCamera(target);
      return;
    }
    const start = cameraRef.current;
    let t0 = 0;
    const step = (now: number) => {
      if (!t0) t0 = now;
      const t = Math.min(1, (now - t0) / 520);
      const ease = 1 - (1 - t) ** 3;
      setCamera({
        x: start.x + (target.x - start.x) * ease,
        y: start.y + (target.y - start.y) * ease,
        scale: start.scale + (target.scale - start.scale) * ease,
      });
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  useEffect(() => {
    const focus = params.get("focus");
    if (!focus) return;
    const node = nodes.find((row) => row.id === focus);
    if (!node) return;
    const frame = window.requestAnimationFrame(() => flyTo(node));
    return () => window.cancelAnimationFrame(frame);
  }, [params, nodes]);

  const detail = camera.scale > 1.05 ? "near" : camera.scale > 0.55 ? "mid" : "far";
  const farFallback = nodes.length > 50 && detail === "far";

  return (
    <div
      data-testid="spatial-canvas"
      className="relative h-[min(78vh,760px)] overflow-hidden rounded-[2rem] border border-border bg-[#0b1220] text-white"
      onWheel={(event) => {
        event.preventDefault();
        const next = Math.max(0.4, Math.min(1.8, camera.scale + (event.deltaY > 0 ? -0.08 : 0.08)));
        setCamera((prev) => {
          const cameraNext = { ...prev, scale: next };
          window.localStorage.setItem(CAMERA_KEY, JSON.stringify(cameraNext));
          return cameraNext;
        });
      }}
      onTouchMove={(event) => {
        if (event.touches.length !== 2) return;
        const dx = event.touches[0].clientX - event.touches[1].clientX;
        const dy = event.touches[0].clientY - event.touches[1].clientY;
        const dist = Math.hypot(dx, dy);
        const prev = Number((event.currentTarget as HTMLDivElement).dataset.pinch || dist);
        (event.currentTarget as HTMLDivElement).dataset.pinch = String(dist);
        if (Math.abs(dist - prev) < 8) return;
        setCamera((camera) => ({ ...camera, scale: Math.max(0.4, Math.min(1.8, camera.scale + (dist > prev ? 0.04 : -0.04))) }));
      }}
      onPointerDown={(event) => {
        if ((event.target as HTMLElement).closest("[data-window]")) return;
        drag.current = { active: true, x: event.clientX, y: event.clientY, vx: 0, vy: 0 };
        (event.currentTarget as HTMLDivElement).setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        if (windowDrag.current) {
          const dx = event.clientX - windowDrag.current.x;
          const dy = event.clientY - windowDrag.current.y;
          windowDrag.current.x = event.clientX;
          windowDrag.current.y = event.clientY;
          const id = windowDrag.current.id;
          setOffsets((prev) => ({ ...prev, [id]: { x: (prev[id]?.x || 0) + dx / camera.scale, y: (prev[id]?.y || 0) + dy / camera.scale } }));
          return;
        }
        if (!drag.current.active) return;
        const dx = event.clientX - drag.current.x;
        const dy = event.clientY - drag.current.y;
        drag.current.x = event.clientX;
        drag.current.y = event.clientY;
        drag.current.vx = dx;
        drag.current.vy = dy;
        setCamera((prev) => ({ ...prev, x: prev.x + dx, y: prev.y + dy }));
      }}
      onPointerUp={() => {
        drag.current.active = false;
        windowDrag.current = null;
      }}
    >
      <div className="absolute left-1/2 top-1/2" style={{ transform: `translate(${camera.x}px, ${camera.y}px) scale(${camera.scale})` }}>
        <svg className="pointer-events-none absolute -left-[520px] -top-[360px] h-[720px] w-[1040px] overflow-visible">
          {links.map((link) => {
            const a = nodes.find((node) => node.id === link.from);
            const b = nodes.find((node) => node.id === link.to);
            if (!a || !b) return null;
            const ao = offsets[a.id] || { x: 0, y: 0 };
            const bo = offsets[b.id] || { x: 0, y: 0 };
            return (
              <line
                key={`${link.from}-${link.to}`}
                x1={a.x + ao.x + 520}
                y1={a.y + ao.y + 360}
                x2={b.x + bo.x + 520}
                y2={b.y + bo.y + 360}
                stroke="rgba(148,163,184,0.35)"
              />
            );
          })}
        </svg>
        {nodes.map((node) => {
          const offset = offsets[node.id] || { x: 0, y: 0 };
          if (farFallback) {
            return (
              <button
                key={node.id}
                type="button"
                className="absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-sky-300"
                style={{ left: node.x + offset.x, top: node.y + offset.y }}
                onClick={() => flyTo(node)}
                aria-label={node.label}
              />
            );
          }
          return (
            <div
              key={node.id}
              data-window={node.id}
              className={`absolute -translate-x-1/2 -translate-y-1/2 ${pulse ? "ring-2 ring-amber-300/70" : ""}`}
              style={{ left: node.x + offset.x, top: node.y + offset.y, zIndex: expanded === node.id ? 5 : 1 }}
              onPointerDown={(event) => {
                event.stopPropagation();
                windowDrag.current = { id: node.id, x: event.clientX, y: event.clientY };
              }}
              onMouseEnter={() => setExpanded((current) => current || node.id)}
            >
              <LiveAppWindow kind={node.kind} title={node.label} detail={detail} expanded={expanded === node.id} />
              <div className="mt-1 flex gap-2 text-[10px]">
                <button type="button" className="underline" onClick={() => flyTo(node)}>
                  Expand
                </button>
                <button type="button" className="underline" onClick={() => router.push(node.href)}>
                  Open full app
                </button>
              </div>
            </div>
          );
        })}
      </div>
      <p className="absolute bottom-3 left-3 text-xs text-slate-300">Drag the space to pan. Drag a window to move it. Scroll to zoom. Expand in place.</p>
    </div>
  );
}
