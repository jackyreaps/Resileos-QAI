"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { CinemaToolDock } from "@/components/studio/cinema-studio";
import { WorldRuntimePanel } from "@/lib/worlds/hub";
import { WORLDS_TOOL_DOCK } from "@/lib/worlds/dock";
import { toolsForPath } from "@/lib/tools/registry";
import { localSuggestions } from "@/lib/ai";
import { stateChange } from "@/lib/overlay/bus";

export function ToolDock() {
  const pathname = usePathname();
  const router = useRouter();
  const tools = toolsForPath(pathname);
  const suggestions = localSuggestions(pathname);
  const [open, setOpen] = useState(false);
  const cinema = (pathname.startsWith("/studio") && !pathname.startsWith("/studio/cinema")) || pathname.startsWith("/video");
  const worlds = pathname.startsWith("/worlds");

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

  if (!tools.length && !cinema && !worlds) return null;

  return (
    <aside className="pointer-events-none fixed bottom-16 right-3 z-40 max-w-[min(22rem,calc(100vw-1.5rem))] space-y-2">
      {cinema ? (
        <div className="pointer-events-auto">
          <CinemaToolDock compact />
        </div>
      ) : null}
      {worlds ? (
        <div className="pointer-events-auto max-h-64 overflow-auto rounded-2xl border border-border bg-card/95 p-2 shadow-lg" data-testid="worlds-runtime-dock">
          <p className="px-1 pb-1 text-[11px] text-muted-foreground">{WORLDS_TOOL_DOCK.length} world tools</p>
          <WorldRuntimePanel worldId="hub" soulId="anon" />
        </div>
      ) : null}
      {tools.length ? (
        <div className="pointer-events-auto rounded-2xl border border-border bg-card/95 p-3 shadow-lg">
          <div className="flex items-center justify-between gap-2">
            <div className="text-xs font-medium">Tools for this room</div>
            <button
              type="button"
              className="text-xs text-muted-foreground"
              aria-expanded={open}
              onClick={() => setOpen((value) => !value)}
            >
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
        </div>
      ) : null}
    </aside>
  );
}
