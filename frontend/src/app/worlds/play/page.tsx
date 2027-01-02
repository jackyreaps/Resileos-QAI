"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { WorldPlayCanvas } from "@/components/worlds/WorldPlayCanvas";
import { WorldPresenceLayer } from "@/components/worlds/WorldPresenceLayer";
import { WorldRuntimePanel } from "@/components/worlds/WorldRuntimePanel";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { stepDone } from "@/lib/overlay/bus";
import { shareUrl, type QuestTrigger, type WorldSession } from "@/lib/worlds";

const enterLocks = new Map<string, Promise<WorldSession>>();

function enterWorldOnce(worldId: string, soulId: string) {
  const key = `${worldId}:${soulId || "anon"}`;
  const pending = enterLocks.get(key);
  if (pending) return pending;
  const next = api<WorldSession>(`/api/worlds/${encodeURIComponent(worldId)}/enter`, {
    method: "POST",
    body: JSON.stringify({ player_id: soulId || "anon", soul_id: soulId }),
  }).finally(() => {
    window.setTimeout(() => enterLocks.delete(key), 1500);
  });
  enterLocks.set(key, next);
  return next;
}

function WorldPlayRoom() {
  const params = useSearchParams();
  const worldId = params.get("id") || "";
  const initialSession = params.get("session") || "";
  const [session, setSession] = useState<WorldSession | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [shareIndividual, setShareIndividual] = useState("alias");
  const [shareGroup, setShareGroup] = useState("contribute");
  const [proveText, setProveText] = useState("");
  const [partnerId, setPartnerId] = useState("");
  const [souls, setSouls] = useState<Array<{ soul_id: string; name: string }>>([]);
  const [coopReady, setCoopReady] = useState("");
  const [coopStatus, setCoopStatus] = useState<Record<string, string>>({});

  const loadSession = useCallback(async (sessionId: string) => {
    const state = await api<WorldSession>(`/api/worlds/sessions/${encodeURIComponent(sessionId)}`);
    setSession(state);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function boot() {
      if (!worldId) {
        setError("Missing world id.");
        setLoading(false);
        return;
      }
      try {
        const listed = await api<{ souls?: Array<{ soul_id: string; name: string }> }>("/api/souls");
        if (!cancelled) setSouls(listed.souls || []);
        if (initialSession) {
          await loadSession(initialSession);
        } else {
          const soulId = listed.souls?.[0]?.soul_id || "";
          const entered = await enterWorldOnce(worldId, soulId);
          if (!cancelled) setSession(entered);
        }
        if (!cancelled) setError("");
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not enter this world.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void boot();
    return () => {
      cancelled = true;
    };
  }, [initialSession, loadSession, worldId]);

  const quests = useMemo(() => session?.active_quests || [], [session]);

  async function visit(location: string) {
    if (!session) return;
    setBusy(location);
    try {
      const result = await api<{ proven: string[]; visited: string[]; status: string }>(
        `/api/worlds/${encodeURIComponent(session.world_id)}/sessions/${encodeURIComponent(session.session_id)}/visit`,
        { method: "POST", body: JSON.stringify({ location }) },
      );
      setSession({ ...session, proven: result.proven || session.proven, visited: result.visited || session.visited });
      setNotice(result.status === "ABSTAINED" ? "That place is not on this world's map." : `Visited ${location}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Visit failed.");
    } finally {
      setBusy("");
    }
  }

  async function saveSharing(nextIndividual: string, nextGroup: string) {
    if (!session) return;
    setShareIndividual(nextIndividual);
    setShareGroup(nextGroup);
    try {
      await api(`/api/worlds/${encodeURIComponent(session.world_id)}/sharing`, {
        method: "POST",
        body: JSON.stringify({
          soul_id: session.soul_id,
          share_individual: nextIndividual,
          share_group: nextGroup,
          alias: session.soul_name || "visitor",
        }),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save sharing.");
    }
  }

  async function prove() {
    if (!session || !proveText.trim()) return;
    setBusy("prove");
    try {
      const result = await api<{ status: string; proven?: string[] }>(
        `/api/worlds/${encodeURIComponent(session.world_id)}/sessions/${encodeURIComponent(session.session_id)}/prove`,
        { method: "POST", body: JSON.stringify({ conclusion: proveText.trim() }) },
      );
      setSession({ ...session, proven: result.proven || session.proven });
      setNotice(
        result.status === "LEARNED_STRUCTURAL" ? `Proved ${proveText.trim()}.` : "That conclusion is not in this world.",
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not prove that conclusion.");
    } finally {
      setBusy("");
    }
  }

  async function startCoop(quest: QuestTrigger) {
    if (!session) return;
    const party = [session.soul_id, partnerId].filter(Boolean);
    setBusy(`coop-${quest.trigger_id}`);
    try {
      await api(`/api/worlds/${encodeURIComponent(session.world_id)}/coop/start`, {
        method: "POST",
        body: JSON.stringify({ trigger_id: quest.trigger_id, party }),
      });
      setCoopReady(`Party started for ${quest.title}.`);
      setCoopStatus((current) => ({ ...current, [quest.trigger_id]: "Party started. Each Soul still needs to contribute." }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start co-op.");
    } finally {
      setBusy("");
    }
  }

  async function contributeCoop(quest: QuestTrigger) {
    if (!session) return;
    setBusy(`contrib-${quest.trigger_id}`);
    try {
      const result = await api<{ ready?: boolean; party_proven?: string[] }>(
        `/api/worlds/${encodeURIComponent(session.world_id)}/coop/contribute`,
        {
          method: "POST",
          body: JSON.stringify({
            trigger_id: quest.trigger_id,
            soul_id: session.soul_id,
            conclusions: session.proven || [],
          }),
        },
      );
      const status = result.ready
        ? `Party ready: ${(result.party_proven || []).join(", ")}`
        : "Contribution recorded. Waiting for the rest of the party.";
      setCoopReady(status);
      setCoopStatus((current) => ({ ...current, [quest.trigger_id]: status }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not contribute.");
    } finally {
      setBusy("");
    }
  }

  async function claim(quest: QuestTrigger) {
    if (!session) return;
    setBusy(quest.trigger_id);
    try {
      const result = await api<{ status: string; missing_derivations?: string[]; trophy_skill?: { skill_id: string } }>(
        `/api/worlds/${encodeURIComponent(session.world_id)}/sessions/${encodeURIComponent(session.session_id)}/verify-quest`,
        { method: "POST", body: JSON.stringify({ trigger_id: quest.trigger_id, soul_id: session.soul_id }) },
      );
      if (result.status === "QUEST_CLEARED") {
        stepDone(session.soul_id, { quest: quest.trigger_id, trophy: result.trophy_skill?.skill_id });
        setNotice(`Quest cleared. Trophy ${result.trophy_skill?.skill_id} minted into your Soul.`);
      } else {
        setNotice(`Still missing: ${(result.missing_derivations || []).join(", ")}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify that quest.");
    } finally {
      setBusy("");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-wide text-muted-foreground">Styx sandboxed world</p>
          <h1 className="text-3xl font-semibold">{session?.world_title || "World session"}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Private memories and vault secrets stay sealed. Isolation {session?.isolation_mode || "pending"}.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/worlds" className="inline-flex h-10 items-center rounded-full border border-border px-4 text-sm">
            Back to lobby
          </Link>
          {worldId ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => navigator.clipboard.writeText(shareUrl(worldId)).catch(() => undefined)}
            >
              Copy share link
            </Button>
          ) : null}
        </div>
      </header>

      {loading ? <p className="text-sm text-muted-foreground">Mounting the world…</p> : null}
      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      {notice ? <p className="text-sm text-muted-foreground">{notice}</p> : null}

      {session ? (
        <section className="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(16rem,0.8fr)]">
          <div className="space-y-3">
            <WorldPlayCanvas preview={session.preview} visited={session.visited || []} onVisit={visit} />
            <div className="flex flex-wrap gap-2">
              {(session.preview?.locations || []).map((location) => (
                <Button
                  key={location}
                  type="button"
                  size="sm"
                  variant={session.visited?.includes(location) ? "secondary" : "outline"}
                  disabled={Boolean(busy)}
                  onClick={() => visit(location)}
                >
                  Visit {location.replace(/_/g, " ")}
                </Button>
              ))}
            </div>
          </div>
          <aside className="space-y-4">
            <div className="rounded-2xl border border-border bg-card p-4">
              <h2 className="text-sm font-medium">Soul</h2>
              <p className="mt-1 text-sm">{session.soul_name || session.soul_id}</p>
              <p className="mt-2 text-xs text-muted-foreground">Proven: {(session.proven || []).join(", ") || "none yet"}</p>
            </div>
            <div className="rounded-2xl border border-border bg-card p-4">
              <h2 className="text-sm font-medium">Prove a conclusion</h2>
              <div className="mt-2 flex gap-2">
                <input
                  className="w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
                  value={proveText}
                  placeholder="bronze_seal_mark"
                  onChange={(event) => setProveText(event.target.value)}
                />
                <Button type="button" size="sm" disabled={Boolean(busy)} onClick={() => prove()}>
                  Prove
                </Button>
              </div>
            </div>
            <div className="rounded-2xl border border-border bg-card p-4">
              <h2 className="text-sm font-medium">Quests</h2>
              <label className="mt-2 block text-xs">
                Co-op partner
                <select
                  className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
                  value={partnerId}
                  onChange={(event) => setPartnerId(event.target.value)}
                >
                  <option value="">Choose a party Soul</option>
                  {souls
                    .filter((soul) => soul.soul_id !== session.soul_id)
                    .map((soul) => (
                      <option key={soul.soul_id} value={soul.soul_id}>
                        {soul.name}
                      </option>
                    ))}
                </select>
              </label>
              {coopReady ? <p className="mt-2 text-xs text-muted-foreground">{coopReady}</p> : null}
              <ul className="mt-3 space-y-3">
                {quests.map((quest) => (
                  <li key={quest.trigger_id} className="rounded-xl border border-border p-3">
                    <div className="font-medium">{quest.title}</div>
                    <p className="mt-1 text-xs text-muted-foreground">Needs {quest.required_derivations.join(", ")}</p>
                    {coopStatus[quest.trigger_id] ? (
                      <p className="mt-1 text-xs">{coopStatus[quest.trigger_id]}</p>
                    ) : null}
                    <div className="mt-2 flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        disabled={Boolean(busy)}
                        onClick={() => claim(quest)}
                      >
                        Verify quest
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={Boolean(busy) || !partnerId}
                        onClick={() => startCoop(quest)}
                      >
                        Start co-op
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={Boolean(busy)}
                        onClick={() => contributeCoop(quest)}
                      >
                        Contribute
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-2xl border border-border bg-card p-4">
              <h2 className="text-sm font-medium">Sharing</h2>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <select
                  className="rounded-xl border border-border bg-background px-3 py-2 text-sm"
                  value={shareIndividual}
                  onChange={(event) => void saveSharing(event.target.value, shareGroup)}
                >
                  <option value="anonymous">Hide my name</option>
                  <option value="alias">Show my hub name</option>
                  <option value="full">Show my full credit</option>
                </select>
                <select
                  className="rounded-xl border border-border bg-background px-3 py-2 text-sm"
                  value={shareGroup}
                  onChange={(event) => void saveSharing(shareIndividual, event.target.value)}
                >
                  <option value="private">Keep my presence private</option>
                  <option value="contribute">Share presence</option>
                  <option value="open">Share presence and notes</option>
                </select>
              </div>
            </div>
            <WorldPresenceLayer worldId={session.world_id} soulId={session.soul_id} />
            <WorldRuntimePanel
              worldId={session.world_id}
              soulId={session.soul_id}
              biome={session.preview?.genre || "meadow"}
              preview={session.preview}
              onScene={(scene) => setSession({ ...session, preview: scene })}
            />
            <div className="rounded-2xl border border-border bg-card p-4 text-xs text-muted-foreground">
              Evidence {session.preview?.meta?.residual_hash?.slice(0, 8)} → {session.preview?.meta?.scene_graph_hash?.slice(0, 8)} →{" "}
              {session.preview?.meta?.render_hash?.slice(0, 8)}
            </div>
          </aside>
        </section>
      ) : null}
    </main>
  );
}

export default function WorldPlayPage() {
  return (
    <Suspense fallback={<main className="px-4 py-8 text-sm text-muted-foreground">Loading world…</main>}>
      <WorldPlayRoom />
    </Suspense>
  );
}
