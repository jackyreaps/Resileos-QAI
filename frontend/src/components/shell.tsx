"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Command } from "cmdk";

import { GlassNav } from "@/components/glass-nav";
import { WorkspaceChrome } from "@/components/workspace-chrome";
import { AcademyCoach } from "@/components/academy/AcademyCoach";
import { OverlayHost } from "@/components/overlay/OverlayHost";
import { SpatialShell } from "@/components/spatial/SpatialShell";
import { APPS } from "@/lib/apps";
import { askSample } from "@/lib/ai";
import { extraCommands } from "@/lib/commands/registry";
import { allTools } from "@/lib/tools/registry";
import { readUiState } from "@/lib/ui-state";
import { WORLDS_COMMANDS } from "@/lib/worlds/commands";

export function Shell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [aiHint, setAiHint] = useState("");
  const recents = useMemo(() => (open ? readUiState().recents : []), [open]);
  const favorites = useMemo(() => (open ? readUiState().favorites : []), [open]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        if (pathname?.startsWith("/docs")) return;
        event.preventDefault();
        setOpen((value) => !value);
      }
      if (event.key === "Escape") setOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const needle = query.trim();
    const timer = window.setTimeout(() => {
      if (needle.length < 8 || !/[?]/.test(needle)) {
        setAiHint("");
        return;
      }
      askSample(needle)
        .then((text) => setAiHint(text.slice(0, 180)))
        .catch(() => setAiHint(""));
    }, 280);
    return () => window.clearTimeout(timer);
  }, [open, query]);

  function go(href: string) {
    setOpen(false);
    router.push(href);
  }

  return (
    <div className="flex min-h-full flex-col">
      <GlassNav onQuickRecall={() => setOpen(true)} />
      <WorkspaceChrome />
      <OverlayHost />
      <Suspense fallback={null}>
        <AcademyCoach />
      </Suspense>
      <div className="flex-1">
        <SpatialShell>{children}</SpatialShell>
      </div>
      {open ? (
        <div className="fixed inset-0 z-50 bg-black/40 p-4" onClick={() => setOpen(false)} role="presentation">
          <Command
            role="dialog"
            aria-modal="true"
            aria-label="Search apps, tools, and facts"
            className="mx-auto mt-24 max-w-lg overflow-hidden rounded-2xl border border-border bg-card shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <Command.Input
              autoFocus
              value={query}
              onValueChange={setQuery}
              placeholder="Jump to an app, tool, or ask a question…"
              className="w-full border-b border-border bg-transparent px-4 py-3 outline-none"
            />
            <Command.List className="max-h-80 overflow-auto p-2">
              <Command.Empty className="px-3 py-6 text-sm text-muted-foreground">No matches.</Command.Empty>
              {aiHint ? <p className="px-3 py-2 text-xs text-muted-foreground">{aiHint}</p> : null}
              {favorites.map((path) => (
                <Command.Item key={`fav-${path}`} value={`favorite ${path}`} className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted" onSelect={() => go(path)}>
                  Favorite · {path}
                </Command.Item>
              ))}
              {recents.map((path) => (
                <Command.Item key={`recent-${path}`} value={`recent ${path}`} className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted" onSelect={() => go(path)}>
                  Recent · {path}
                </Command.Item>
              ))}
              {APPS.map((app) => (
                <Command.Item
                  key={app.href}
                  value={`${app.name} ${app.blurb}`}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => go(app.href)}
                >
                  {app.name}
                </Command.Item>
              ))}
              {allTools().map((tool) => (
                <Command.Item
                  key={tool.id}
                  value={`${tool.name} ${tool.blurb}`}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => go(tool.href || "/")}
                >
                  {tool.name}
                </Command.Item>
              ))}
              {extraCommands().map((item) => (
                <Command.Item
                  key={item.id}
                  value={`${item.name} ${item.blurb || ""} ${item.keywords || ""}`}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => {
                    item.run?.();
                    go(item.href || "/");
                  }}
                >
                  {item.name}
                </Command.Item>
              ))}
              <Command.Item
                value="Chat recall"
                className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                onSelect={() => go("/chat?recall=1")}
              >
                Search saved facts in Chat
              </Command.Item>
              {query.trim() ? (
                <Command.Item
                  value={`ask ${query}`}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => go(`/chat?ask=${encodeURIComponent(query.trim())}`)}
                >
                  Ask Chat: {query.trim()}
                </Command.Item>
              ) : null}
              {WORLDS_COMMANDS.map((command) => (
                <Command.Item
                  key={command.id}
                  value={`${command.label} ${command.hint}`}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => go(command.href)}
                >
                  {command.label}
                </Command.Item>
              ))}
              <Command.Item
                value="Cinema"
                className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                onSelect={() => go("/studio/cinema")}
              >
                Cinema timeline and mix
              </Command.Item>
            </Command.List>
          </Command>
        </div>
      ) : null}
    </div>
  );
}
