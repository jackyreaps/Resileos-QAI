"use client";

import { useState } from "react";

import { FlipToggle } from "@/components/dimension/FlipToggle";

export function RightMenu() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        className="fixed right-3 top-20 z-40 rounded-full border border-white/15 bg-slate-950/70 px-3 py-1 text-xs text-white"
        onClick={() => setOpen((value) => !value)}
      >
        Menu
      </button>
      <aside className={`right-menu ${open ? "is-open" : ""}`} data-testid="right-menu">
        <div className="text-sm font-medium">View</div>
        <p className="mt-1 text-xs text-slate-300">Flip between the classic 2D room and the 3D place. They stay in sync.</p>
        <div className="mt-3">
          <FlipToggle />
        </div>
      </aside>
    </>
  );
}
