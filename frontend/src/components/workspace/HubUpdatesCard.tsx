"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { DreamEvolutionItem, HubUpdatesPayload } from "@/lib/types";
import { learningToast } from "@/lib/overlay/bus";

function categoryLabel(category: string): string {
  if (category === "verbal") return "Phrasing";
  if (category === "visual") return "Visual Style";
  if (category === "video") return "Clip Style";
  if (category === "voice") return "Voice Style";
  return "Update";
}

export function HubUpdatesCard({ hubId = "anon" }: { hubId?: string }) {
  const [data, setData] = useState<HubUpdatesPayload | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    const payload = await api<HubUpdatesPayload>(`/api/hub/updates?hub_id=${encodeURIComponent(hubId)}`);
    setData(payload);
    setError("");
  }, [hubId]);

  useEffect(() => {
    let cancelled = false;
    api<HubUpdatesPayload>(`/api/hub/updates?hub_id=${encodeURIComponent(hubId)}`)
      .then((payload) => {
        if (cancelled) return;
        setData(payload);
        setError("");
        if (payload.evolutions?.length) learningToast("New learning notes", `${payload.evolutions.length} items waiting`);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setData(null);
        setError(err.message || "Hub updates are unavailable.");
      });
    return () => {
      cancelled = true;
    };
  }, [hubId]);

  async function runDreamPass() {
    setBusy("run");
    try {
      await api(`/api/hub/${encodeURIComponent(hubId)}/dream/run`, {
        method: "POST",
        body: JSON.stringify({ force: true }),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dream pass failed.");
    } finally {
      setBusy("");
    }
  }

  async function act(item: DreamEvolutionItem, action: "approve" | "revert") {
    setBusy(`${action}:${item.item_id}`);
    const previous = data;
    if (previous) {
      setData({
        ...previous,
        evolutions: (previous.evolutions || []).filter((row) => row.item_id !== item.item_id),
      });
    }
    try {
      await api(`/api/hub/${encodeURIComponent(hubId)}/dream/diff/${encodeURIComponent(item.item_id)}/${action}`, {
        method: "POST",
        body: JSON.stringify({ category: item.category }),
      });
      await load();
    } catch (err) {
      setData(previous);
      setError(err instanceof Error ? err.message : "Could not update that item.");
    } finally {
      setBusy("");
    }
  }

  const evolutions = data?.evolutions || [];
  const consolidations = data?.consolidations || [];

  return (
    <div className="rounded-xl border border-border p-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <div className="text-sm font-medium">Hub Updates · Dream Evolution</div>
          <p className="text-xs text-muted-foreground">Plain-English changes stay pending until you approve them.</p>
        </div>
        <Button size="sm" variant="ghost" onClick={() => void runDreamPass()} disabled={busy === "run"}>
          {busy === "run" ? "Running…" : "Run Dream Pass"}
        </Button>
      </div>
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
      {data?.checkpoint_hash ? (
        <p className="mt-2 font-mono text-[10px] text-muted-foreground">Checkpoint {data.checkpoint_hash.slice(0, 12)}</p>
      ) : null}
      {consolidations.length ? (
        <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
          {consolidations.map((row) => (
            <li key={row.template_id}>
              {row.template_id}: {row.derived_count ?? "—"} connected {row.derived_count === 1 ? "fact" : "facts"} from{" "}
              {row.triple_count ?? "—"} saved facts
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-xs text-muted-foreground">No consolidation data yet.</p>
      )}
      {typeof data?.kept_renders === "number" ? (
        <p className="mt-2 text-xs text-muted-foreground">
          {data.kept_renders} kept {data.kept_renders === 1 ? "render" : "renders"}
          {typeof data.discarded_renders === "number" ? ` · ${data.discarded_renders} discarded` : ""}
        </p>
      ) : null}
      {evolutions.length ? (
        <ul className="mt-3 space-y-2">
          {evolutions.map((item) => (
            <li key={item.item_id} className="rounded-lg bg-muted px-3 py-2">
              <div className="flex items-center gap-2">
                <span className="rounded-full border border-border px-2 py-0.5 text-[10px]">{categoryLabel(item.category)}</span>
                <span className="text-xs font-medium">{item.title}</span>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{item.description}</p>
              <p className="mt-1 text-[10px] text-muted-foreground">
                {typeof item.confidence === "number" ? `${Math.round(item.confidence * 100)}% confidence` : null}
                {typeof item.support_count === "number" ? ` · ${item.support_count} confirmed turns` : null}
                {typeof item.kept_count === "number" ? ` · ${item.kept_count} kept renders` : null}
              </p>
              <div className="mt-2 flex gap-2">
                <Button size="sm" onClick={() => void act(item, "approve")} disabled={Boolean(busy)}>
                  Approve
                </Button>
                <Button size="sm" variant="outline" onClick={() => void act(item, "revert")} disabled={Boolean(busy)}>
                  Revert
                </Button>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-xs text-muted-foreground">No dream evolution items yet.</p>
      )}
    </div>
  );
}
