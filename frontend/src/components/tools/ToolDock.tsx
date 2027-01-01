"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { LiquidSurface } from "@/components/visual/LiquidSurface";
import { toolsForPath } from "@/lib/tools/registry";
import { localSuggestions } from "@/lib/ai";
import { stateChange } from "@/lib/overlay/bus";

export function ToolDock() {
  const pathname = usePathname();
  const router = useRouter();
  const tools = toolsForPath(pathname);
  const suggestions = localSuggestions(pathname);
  const [open, setOpen] = useState(true);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      if (window.innerWidth < 768) setOpen(false);
    });
    return () => window.cancelAnimationFrame(frame);
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) return;
      if (event.key.toLowerCase() === "l" && !event.metaKey && !event.ctrlKey) {
        router.push(`/academy?learn=${encodeURIComponent(pathname)}`);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pathname, router]);

  if (!tools.length) return null;

  return (
    <aside className="pointer-events-none fixed bottom-3 left-3 z-40 max-w-[min(22rem,calc(100vw-1.5rem))]">
      <LiquidSurface className="pointer-events-auto rounded-2xl border border-border p-3 shadow-lg">
        <div className="flex items-center justify-between gap-2">
          <div className="text-xs font-medium">Tools for this room</div>
          <button type="button" className="text-xs text-muted-foreground" onClick={() => setOpen((value) => !value)}>
            {open ? "Hide" : "Show"}
          </button>
        </div>
        {open ? (
          <>
          <p className="mt-2 text-[11px] text-muted-foreground">Suggested: {suggestions.join(" · ")}</p>
          <ul className="mt-2 grid max-h-48 gap-1 overflow-auto">
            {tools.map((tool) => (
              <li key={tool.id}>
                <Link
                  href={tool.href || pathname}
                  data-coach={tool.id}
                  className="block rounded-xl px-2 py-1.5 text-left text-xs hover:bg-muted"
                  onClick={() => stateChange(tool.app, "tool", tool.name.slice(0, 24))}
                >
                  <span className="font-medium">{tool.name}</span>
                  {tool.status === "soon" ? <span className="ml-1 text-muted-foreground">· coming soon</span> : null}
                  <span className="mt-0.5 block text-muted-foreground">{tool.blurb}</span>
                </Link>
              </li>
            ))}
          </ul>
          </>
        ) : null}
      </LiquidSurface>
    </aside>
  );
}
