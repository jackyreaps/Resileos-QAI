"use client";

import { useEffect, useState } from "react";

import {
  WorldPresenceLayer,
  WorldRuntimePanel,
  WorldsMiniWindow,
  WORLDS_HUB_MOUNTS,
} from "@/lib/worlds/hub";
import { hubApi } from "@/lib/hub-cache";
import type { WorldCard } from "@/lib/worlds";

/** Mounts the World Forge hub exports on the spatial home. */
export function WorldsHubMount() {
  const [worldId, setWorldId] = useState("");
  const [soulId, setSoulId] = useState("anon");

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      hubApi<{ worlds?: WorldCard[] }>("/api/worlds/directory?sort=rank").catch(() => ({ worlds: [] })),
      hubApi<{ souls?: Array<{ soul_id: string }> }>("/api/souls").catch(() => ({ souls: [] })),
    ]).then(([directory, souls]) => {
      if (cancelled) return;
      setWorldId(directory.worlds?.[0]?.world_id || "");
      setSoulId(souls.souls?.[0]?.soul_id || "anon");
    });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="space-y-3" data-testid="worlds-hub-mount" data-worlds-mounts={WORLDS_HUB_MOUNTS.map((item) => item.id).join(" ")}>
      <WorldsMiniWindow />
      {worldId ? (
        <div className="grid gap-3 lg:grid-cols-2">
          <WorldPresenceLayer worldId={worldId} soulId={soulId} />
          <WorldRuntimePanel worldId={worldId} soulId={soulId} />
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">Open World Forge to start a live world session.</p>
      )}
    </section>
  );
}
