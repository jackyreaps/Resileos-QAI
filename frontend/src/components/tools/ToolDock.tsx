"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { CinemaToolDock } from "@/components/studio/cinema-studio";
import { LiquidSurface } from "@/components/visual/LiquidSurface";
import { toolsForPath } from "@/lib/tools/registry";
import { api } from "@/lib/api";
import { readAcademySession, trialForPath, type TrialsPayload } from "@/lib/chiron";
import { localSuggestions } from "@/lib/ai";
import { stateChange } from "@/lib/overlay/bus";

export function ToolDock() {
  const pathname = usePathname();
  const router = useRouter();
  const tools = toolsForPath(pathname);
  const suggestions = localSuggestions(pathname);
  const [open, setOpen] = useState(true);
  const [lockNote, setLockNote] = useState("");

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
        const mapped = trialForPath(pathname);
        router.push(mapped ? `${mapped.prefix}?trial=${mapped.trialId}&learn=${encodeURIComponent(pathname)}` : `/academy?learn=${encodeURIComponent(pathname)}`);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pathname, router]);

  useEffect(() => {
    const mapped = trialForPath(pathname);
    const soulId = readAcademySession().soulId;
    const frame = window.requestAnimationFrame(() => {
      if (!mapped) {
        setLockNote("");
        return;
      }
      if (!soulId) {
        setLockNote(`Learn this app starts ${mapped.title}.`);
        return;
      }
      api<TrialsPayload>(`/api/chiron/${encodeURIComponent(soulId)}/trials`)
        .then((payload) => {
          const row = payload.trials.find((item) => item.trial.trial_id === mapped.trialId);
          if (!row || row.progress.status === "LOCKED") setLockNote(`Locked until ${mapped.title}.`);
          else if (row.progress.status !== "GRADUATED") setLockNote(`Practice ${mapped.title} to unlock the full tool set.`);
          else setLockNote("");
        })
        .catch(() => setLockNote(""));
    });
    return () => window.cancelAnimationFrame(frame);
  }, [pathname]);

  if (!tools.length) return null;
  const cinema = pathname.startsWith("/studio") || pathname.startsWith("/video");

  return (
    <aside className="pointer-events-none fixed bottom-3 left-3 z-40 max-w-[min(22rem,calc(100vw-1.5rem))] space-y-2">
      {cinema ? (
        <div className="pointer-events-auto">
          <CinemaToolDock />
        </div>
      ) : null}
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
          {lockNote ? <p className="mt-1 text-[11px] text-amber-700" data-testid="tool-lock-note">{lockNote}</p> : null}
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
