"use client";

import { useEffect, useRef, useState } from "react";

export function AgentEye({
  blink = false,
  widen = false,
  red = false,
  tone,
}: {
  blink?: boolean;
  widen?: boolean;
  red?: boolean;
  tone?: "green" | "yellow" | "red";
}) {
  const host = useRef<HTMLSpanElement>(null);
  const [pupil, setPupil] = useState({ x: 0, y: 0 });
  const [lid, setLid] = useState(false);
  const [seenBlink, setSeenBlink] = useState(blink);
  const alert = red || tone === "red";
  const caution = !alert && tone === "yellow";
  const calm = !alert && !caution && tone === "green";

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function look(clientX: number, clientY: number) {
      const box = host.current?.getBoundingClientRect();
      if (!box) return;
      const x = ((clientX - (box.left + box.width / 2)) / Math.max(box.width, 1)) * 6;
      const y = ((clientY - (box.top + box.height / 2)) / Math.max(box.height, 1)) * 4;
      setPupil({ x: Math.max(-4, Math.min(4, x)), y: Math.max(-2.5, Math.min(2.5, y)) });
    }
    function onPointer(event: PointerEvent) {
      look(event.clientX, event.clientY);
    }
    function onFocus(event: FocusEvent) {
      const target = event.target as HTMLElement | null;
      const box = target?.getBoundingClientRect();
      if (box) look(box.left + box.width / 2, box.top + box.height / 2);
    }
    window.addEventListener("pointermove", onPointer);
    window.addEventListener("focusin", onFocus);
    let scan = 0;
    if (!reduce) {
      scan = window.setInterval(() => {
        setPupil((prev) => ({ x: prev.x === 0 ? 2.4 : prev.x > 0 ? -2.4 : 0, y: 0 }));
      }, 2400);
    }
    return () => {
      window.removeEventListener("pointermove", onPointer);
      window.removeEventListener("focusin", onFocus);
      if (scan) window.clearInterval(scan);
    };
  }, []);

  if (blink !== seenBlink) {
    setSeenBlink(blink);
    if (blink) setLid(true);
  }

  useEffect(() => {
    if (!lid) return;
    const timer = window.setTimeout(() => setLid(false), 160);
    return () => window.clearTimeout(timer);
  }, [lid]);

  const scale = alert || widen ? 1.4 : 1;
  const pupilColor = alert ? "#dc2626" : caution ? "#ca8a04" : calm ? "#16a34a" : "#1d4ed8";
  return (
    <span
      ref={host}
      role="img"
      aria-label={alert ? "Agent eye, conflict" : caution ? "Agent eye, watching" : "Agent eye"}
      className="relative inline-block overflow-hidden rounded-full border border-black/20 bg-[#f8fafc] shadow-inner"
      style={{
        width: 24,
        height: 16,
        transform: `scale(${scale})`,
        background: alert ? "#fecaca" : caution ? "#fef3c7" : "#f8fafc",
        boxShadow: alert ? "0 0 0 3px rgba(220,38,38,0.28)" : "inset 0 0 0 1px rgba(15,23,42,0.08)",
      }}
    >
      <span
        className="absolute rounded-full"
        style={{
          width: 7,
          height: 7,
          left: 8.5 + pupil.x,
          top: 4.5 + pupil.y,
          background: pupilColor,
          transition: "left 80ms linear, top 80ms linear",
        }}
      />
      <span
        className="absolute inset-x-0 top-0 bg-[#0f172a]"
        style={{ height: lid ? 16 : 0, transition: "height 80ms ease" }}
      />
    </span>
  );
}
