"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

type RuntimeStatus = {
  runtime?: Record<string, string>;
  photo_backends?: Array<{ name: string; label: string; gpu_worker_configured?: boolean }>;
};

export function WorldRuntimePanel({
  worldId,
  soulId,
  biome = "meadow",
}: {
  worldId: string;
  soulId: string;
  biome?: string;
}) {
  const [status, setStatus] = useState<RuntimeStatus>({});
  const [loaded, setLoaded] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    api<RuntimeStatus>("/api/worlds/runtime")
      .then(setStatus)
      .catch(() => setStatus({}));
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadRuntime() {
      const ready: string[] = [];
      try {
        await import("three");
        ready.push("three");
      } catch {
        ready.push("three unavailable");
      }
      try {
        await import("three-bvh-csg");
        ready.push("three-bvh-csg");
      } catch {
        ready.push("CSG preview unavailable");
      }
      try {
        await import("@dimforge/rapier3d-compat");
        ready.push("Rapier");
      } catch {
        ready.push("Rapier unavailable");
      }
      try {
        await import("recast-navigation");
        ready.push("recast-navigation");
      } catch {
        ready.push("recast unavailable");
      }
      try {
        await import("three.quarks");
        ready.push("three.quarks");
      } catch {
        ready.push("quarks unavailable");
      }
      try {
        const Tone = await import("tone");
        ready.push("Tone.js");
        const synth = new Tone.Synth().toDestination();
        const note = biome === "mystery" ? "A3" : biome === "logic" ? "E4" : "C4";
        synth.triggerAttackRelease(note, "8n");
      } catch {
        ready.push("Tone.js unavailable");
      }
      if (!cancelled) setLoaded(ready);
    }
    void loadRuntime();
    return () => {
      cancelled = true;
    };
  }, [biome]);

  async function runCsg(op: "dig" | "cut" | "combine") {
    setBusy(op);
    try {
      const scene = await api<{ nodes?: Record<string, unknown> }>(`/api/worlds/${encodeURIComponent(worldId)}`);
      const target = Object.keys(scene.nodes || {})[0] || "";
      const detail = await api<{ preview?: { nodes?: Record<string, unknown> } }>(
        `/api/worlds/${encodeURIComponent(worldId)}`,
      );
      const nodeId = Object.keys(detail.preview?.nodes || {})[0] || target;
      await api(`/api/worlds/${encodeURIComponent(worldId)}/csg`, {
        method: "POST",
        body: JSON.stringify({ soul_id: soulId, op, target: nodeId, tool: Object.keys(detail.preview?.nodes || {})[1] || "" }),
      });
      setNotice(`${op} recorded on the scene graph.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "CSG failed");
    } finally {
      setBusy("");
    }
  }

  async function importPhoto() {
    setBusy("import");
    try {
      const result = await api<{ backend?: { label?: string } }>(`/api/worlds/${encodeURIComponent(worldId)}/import-photo`, {
        method: "POST",
        body: JSON.stringify({ soul_id: soulId, backend: "trellis2", image: "browser-photo", hint: biome }),
      });
      setNotice(result.backend?.label || "Imported");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy("");
    }
  }

  return (
    <section className="rounded-2xl border border-border bg-card p-4" data-world-runtime={worldId}>
      <h2 className="text-sm font-medium">World runtime</h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Physics and navigation stay deterministic on the server. The browser loads Rapier, recast, quarks, and Tone.js
        when those packages start.
      </p>
      <p className="mt-2 text-xs">{loaded.join(" · ") || "Loading runtime…"}</p>
      <p className="mt-1 text-xs text-muted-foreground">
        {(status.photo_backends || []).map((row) => row.label).join(" · ")}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button type="button" size="sm" variant="outline" disabled={Boolean(busy)} onClick={() => runCsg("dig")}>
          Dig
        </Button>
        <Button type="button" size="sm" variant="outline" disabled={Boolean(busy)} onClick={() => runCsg("cut")}>
          Cut
        </Button>
        <Button type="button" size="sm" variant="outline" disabled={Boolean(busy)} onClick={() => runCsg("combine")}>
          Combine
        </Button>
        <Button type="button" size="sm" disabled={Boolean(busy)} onClick={() => importPhoto()}>
          Import photo mesh
        </Button>
      </div>
      {notice ? <p className="mt-2 text-xs">{notice}</p> : null}
    </section>
  );
}
