"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Command } from "cmdk";

import { GlassNav } from "@/components/glass-nav";
import { APPS } from "@/lib/apps";
import { WORLDS_COMMANDS } from "@/lib/worlds/commands";

export function Shell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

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

  return (
    <div className="flex min-h-full flex-col">
      <GlassNav onQuickRecall={() => setOpen(true)} />
      <div className="flex-1">{children}</div>
      {open ? (
        <div className="fixed inset-0 z-50 bg-black/40 p-4" onClick={() => setOpen(false)}>
          <Command
            className="mx-auto mt-24 max-w-lg overflow-hidden rounded-2xl border border-border bg-card shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <Command.Input
              autoFocus
              placeholder="Jump to an app or recall a fact…"
              className="w-full border-b border-border bg-transparent px-4 py-3 outline-none"
            />
            <Command.List className="max-h-80 overflow-auto p-2">
              <Command.Empty className="px-3 py-6 text-sm text-muted-foreground">No matches.</Command.Empty>
              {APPS.map((app) => (
                <Command.Item
                  key={app.href}
                  value={app.name}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => {
                    setOpen(false);
                    router.push(app.href);
                  }}
                >
                  {app.name}
                </Command.Item>
              ))}
              <Command.Item
                value="Chat recall"
                className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                onSelect={() => {
                  setOpen(false);
                  router.push("/chat?recall=1");
                }}
              >
                Search saved facts in Chat
              </Command.Item>
              {WORLDS_COMMANDS.map((command) => (
                <Command.Item
                  key={command.id}
                  value={command.label}
                  className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                  onSelect={() => {
                    setOpen(false);
                    router.push(command.href);
                  }}
                >
                  {command.label}
                </Command.Item>
              ))}
              <Command.Item
                value="Cinema"
                className="cursor-pointer rounded-xl px-3 py-2 text-sm data-[selected=true]:bg-muted"
                onSelect={() => {
                  setOpen(false);
                  router.push("/studio/cinema");
                }}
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
