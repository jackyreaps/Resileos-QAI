"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { WorldCover } from "@/components/worlds/WorldCover";
import { api } from "@/lib/api";
import { GENRE_LABELS, integrityLabel, type WorldCard } from "@/lib/worlds";

/** Live mini-window for the PR #79 spatial surface. Safe to mount on /worlds today. */
export function WorldsMiniWindow() {
  const [worlds, setWorlds] = useState<WorldCard[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api<{ worlds: WorldCard[] }>("/api/worlds/directory?sort=rank")
      .then((payload) => {
        if (!cancelled) setWorlds((payload.worlds || []).slice(0, 3));
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="rounded-2xl border border-border bg-card p-3" data-mini-window="worlds">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium">World Forge</h2>
        <Link href="/worlds" className="text-xs underline">
          Open lobby
        </Link>
      </div>
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
      <ul className="mt-2 space-y-2">
        {worlds.map((world) => (
          <li key={world.world_id} className="overflow-hidden rounded-xl border border-border">
            <WorldCover recipeId={world.cover_recipe_id} title={world.title} />
            <div className="flex items-center justify-between px-2 py-1 text-xs">
              <span>{GENRE_LABELS[world.genre]}</span>
              <span>{integrityLabel(world.metrics)}</span>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export { WORLDS_TOOL_DOCK } from "@/lib/worlds/dock";
export { WORLDS_COMMANDS } from "@/lib/worlds/commands";
export { WORLDS_HUB_MOUNTS } from "@/lib/worlds/hub";
