"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { readUiState, rememberVisit, toggleFavorite, writeUiState } from "@/lib/ui-state";
import { learningToast } from "@/lib/overlay/bus";

export function WorkspaceChrome() {
  const pathname = usePathname();
  const router = useRouter();
  const [online, setOnline] = useState(true);
  const [state, setState] = useState({ recents: [] as string[], favorites: [] as string[], lastPath: "/", tipsDismissed: false });
  const [tip, setTip] = useState(true);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setState(rememberVisit(pathname));
      setTip(!readUiState().tipsDismissed);
      setOnline(navigator.onLine);
    });
    const on = () => setOnline(true);
    const off = () => {
      setOnline(false);
      learningToast("You are offline", "Saved screens still work. Live checks will retry when you reconnect.");
    };
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, [pathname]);

  const share = typeof window !== "undefined" ? window.location.href : pathname;

  return (
    <div className="border-b border-border bg-card/70 px-3 py-2 text-xs">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2">
        {!online ? <span className="rounded-full bg-amber-100 px-2 py-1 text-amber-900">Offline. Showing the last saved screen.</span> : null}
        <button
          type="button"
          className="rounded-full border border-border px-2 py-1"
          onClick={() => setState(toggleFavorite(pathname))}
          aria-pressed={state.favorites.includes(pathname)}
        >
          {state.favorites.includes(pathname) ? "Favorited" : "Favorite"}
        </button>
        <button
          type="button"
          className="rounded-full border border-border px-2 py-1"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(share);
              learningToast("Link copied", "This view has a shareable address.");
            } catch {
              learningToast("Copy failed", share);
            }
          }}
        >
          Copy link
        </button>
        <Button type="button" size="sm" variant="ghost" onClick={() => router.back()}>
          Back
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={() => router.forward()}>
          Forward
        </Button>
        {state.recents.slice(0, 4).map((path) => (
          <Link key={path} href={path} className="rounded-full bg-muted px-2 py-1">
            {path}
          </Link>
        ))}
        {tip ? (
          <span className="text-muted-foreground">
            Tip: press ⌘K to search every app and tool.{" "}
            <button
              type="button"
              className="underline"
              onClick={() => {
                writeUiState({ tipsDismissed: true });
                setTip(false);
              }}
            >
              Hide tips
            </button>
          </span>
        ) : null}
      </div>
    </div>
  );
}
