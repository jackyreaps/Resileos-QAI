"use client";

import { useEffect, useState } from "react";

import { subscribeOverlay } from "@/lib/overlay/bus";

type Piece = { title: string; copy: string };

export function SetPieceHost() {
  const [piece, setPiece] = useState<Piece | null>(null);

  useEffect(() => {
    function show(title: string, copy: string) {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      setPiece({ title, copy });
      window.setTimeout(() => setPiece(null), 1800);
    }
    const onPiece = (event: Event) => {
      const detail = (event as CustomEvent<Piece>).detail;
      if (detail?.title) show(detail.title, detail.copy || "");
    };
    window.addEventListener("resileos:setpiece", onPiece);
    const unsub = subscribeOverlay((event) => {
      if (event.type === "trial") show("Trial unlocked", event.title || "Academy progress");
      if (event.type === "commons") show("Commons updated", event.detail || "A hub shared something");
      if (event.type === "learning") show(event.title || "Learned", event.detail || "");
    });
    return () => {
      window.removeEventListener("resileos:setpiece", onPiece);
      unsub();
    };
  }, []);

  if (!piece) return null;
  return (
    <div className="pointer-events-none fixed inset-0 z-[70] flex items-center justify-center" data-testid="set-piece">
      <div className="rounded-[2rem] border border-white/20 bg-slate-950/80 px-8 py-6 text-center text-white shadow-2xl">
        <div className="text-xs uppercase tracking-[0.2em] text-sky-200">Moment</div>
        <div className="mt-2 text-2xl font-semibold">{piece.title}</div>
        {piece.copy ? <p className="mt-1 text-sm text-slate-200">{piece.copy}</p> : null}
      </div>
    </div>
  );
}
