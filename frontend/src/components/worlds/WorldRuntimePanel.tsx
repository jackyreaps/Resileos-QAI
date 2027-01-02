"use client";

import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { ScenePreview } from "@/lib/worlds";

type RuntimeStatus = {
  runtime?: Record<string, string>;
  photo_backends?: Array<{ name: string; label: string; gpu_worker_configured?: boolean }>;
};

export function WorldRuntimePanel({
  worldId,
  soulId,
  biome = "meadow",
  preview,
  onScene,
}: {
  worldId: string;
  soulId: string;
  biome?: string;
  preview?: ScenePreview | null;
  onScene?: (scene: ScenePreview) => void;
}) {
  const [status, setStatus] = useState<RuntimeStatus>({});
  const [loaded, setLoaded] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [target, setTarget] = useState("");
  const [tool, setTool] = useState("");
  const [backend, setBackend] = useState("cpu_placeholder");
  const [goal, setGoal] = useState("");
  const nodeIds = useMemo(() => Object.keys(preview?.nodes || {}), [preview]);
  const targetId = target && nodeIds.includes(target) ? target : nodeIds[0] || "";
  const toolId = tool && nodeIds.includes(tool) ? tool : nodeIds[1] || nodeIds[0] || "";
  const goalId = goal && nodeIds.includes(goal) ? goal : nodeIds[0] || "";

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
        await import("tone");
        ready.push("Tone.js");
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
      const scene = await api<ScenePreview>(`/api/worlds/${encodeURIComponent(worldId)}/csg`, {
        method: "POST",
        body: JSON.stringify({ soul_id: soulId, op, target: targetId, tool: toolId }),
      });
      onScene?.(scene);
      setNotice(`${op} recorded on the scene graph.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "CSG failed");
    } finally {
      setBusy("");
    }
  }

  async function importPhoto(file: File | null) {
    if (!file) return;
    setBusy("import");
    try {
      const buffer = await file.arrayBuffer();
      const bytes = new Uint8Array(buffer);
      let binary = "";
      bytes.forEach((value) => {
        binary += String.fromCharCode(value);
      });
      const result = await api<{ backend?: { label?: string }; preview?: ScenePreview }>(
        `/api/worlds/${encodeURIComponent(worldId)}/import-photo`,
        {
          method: "POST",
          body: JSON.stringify({
            soul_id: soulId,
            backend,
            image_b64: btoa(binary),
            hint: biome,
          }),
        },
      );
      if (result.preview) onScene?.(result.preview);
      setNotice(result.backend?.label || "Imported");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy("");
    }
  }

  async function playAmbience() {
    setBusy("audio");
    try {
      const Tone = await import("tone");
      await Tone.start();
      const synth = new Tone.Synth().toDestination();
      const note = biome.includes("mystery") ? "A3" : biome.includes("logic") ? "E4" : "C4";
      synth.triggerAttackRelease(note, "8n");
      setNotice("Biome ambience started.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Tone.js could not start");
    } finally {
      setBusy("");
    }
  }

  async function stepNpc() {
    setBusy("npc");
    try {
      const moved = await api<{ status?: string; path?: number[][] }>(`/api/worlds/${encodeURIComponent(worldId)}/npc-step`, {
        method: "POST",
        body: JSON.stringify({ npc_id: nodeIds[0] || "", goal_node: goalId }),
      });
      setNotice(
        moved.status === "OK"
          ? `NPC path has ${(moved.path || []).length} steps on the internal navmesh.`
          : "NPC could not path to that place.",
      );
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "NPC step failed");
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
      <div className="mt-3 grid gap-2">
        <label className="text-xs">
          Edit target
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
            value={targetId}
            onChange={(event) => setTarget(event.target.value)}
          >
            {nodeIds.map((id) => (
              <option key={id} value={id}>
                {preview?.nodes[id]?.label || id}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs">
          Combine with
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
            value={toolId}
            onChange={(event) => setTool(event.target.value)}
          >
            {nodeIds.map((id) => (
              <option key={id} value={id}>
                {preview?.nodes[id]?.label || id}
              </option>
            ))}
          </select>
        </label>
      </div>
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
      </div>
      <div className="mt-3 grid gap-2">
        <label className="text-xs">
          Photo backend
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
            value={backend}
            onChange={(event) => setBackend(event.target.value)}
          >
            {(status.photo_backends || [{ name: "cpu_placeholder", label: "CPU placeholder" }]).map((row) => (
              <option key={row.name} value={row.name}>
                {row.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs">
          Import a photo mesh
          <input
            className="mt-1 block w-full text-xs"
            type="file"
            accept="image/*"
            disabled={Boolean(busy)}
            onChange={(event) => void importPhoto(event.target.files?.[0] || null)}
          />
        </label>
        <label className="text-xs">
          NPC goal
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
            value={goalId}
            onChange={(event) => setGoal(event.target.value)}
          >
            {nodeIds.map((id) => (
              <option key={id} value={id}>
                {preview?.nodes[id]?.label || id}
              </option>
            ))}
          </select>
        </label>
        <Button type="button" size="sm" variant="outline" disabled={Boolean(busy)} onClick={() => stepNpc()}>
          Step NPC
        </Button>
        <Button type="button" size="sm" variant="outline" disabled={Boolean(busy)} onClick={() => playAmbience()}>
          Play biome ambience
        </Button>
      </div>
      {notice ? <p className="mt-2 text-xs">{notice}</p> : null}
    </section>
  );
}
