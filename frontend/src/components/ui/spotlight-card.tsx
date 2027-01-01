"use client";

import { useRef } from "react";

import { cn } from "@/lib/utils";

export function SpotlightCard({ children, className }: { children: React.ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div
      ref={ref}
      className={cn("relative overflow-hidden rounded-2xl border border-border bg-card p-5", className)}
      onPointerMove={(event) => {
        const box = ref.current?.getBoundingClientRect();
        if (!box || !ref.current) return;
        ref.current.style.setProperty("--spot-x", `${event.clientX - box.left}px`);
        ref.current.style.setProperty("--spot-y", `${event.clientY - box.top}px`);
      }}
    >
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-200 group-hover:opacity-100"
        style={{
          background: "radial-gradient(180px circle at var(--spot-x, 50%) var(--spot-y, 50%), rgba(45,212,191,0.18), transparent 55%)",
          opacity: 1,
        }}
      />
      <div className="relative">{children}</div>
    </div>
  );
}
