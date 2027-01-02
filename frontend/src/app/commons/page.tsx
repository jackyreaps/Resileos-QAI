"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";

import { AgentStrip } from "@/components/characters/AgentStrip";
import { MonikerBadge } from "@/components/social/MonikerBadge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { CommonsPost, Moniker } from "@/lib/social";

type SoulRow = { soul_id: string; name: string };

const INDIVIDUAL = [
  { id: "anonymous", label: "Hide my name" },
  { id: "alias", label: "Show my hub name" },
  { id: "full", label: "Show my full credit" },
] as const;

const GROUP = [
  { id: "private", label: "Keep my work private" },
  { id: "contribute", label: "Share finished looks" },
  { id: "open", label: "Share looks and notes" },
] as const;

const CIRCLES = [
  { id: "cinema", label: "Cinema" },
  { id: "code", label: "Code" },
  { id: "world", label: "World" },
  { id: "open", label: "Open" },
] as const;

export default function CommonsPage() {
  const [souls, setSouls] = useState<SoulRow[]>([]);
  const [soulId, setSoulId] = useState("");
  const [hubId, setHubId] = useState("studio");
  const [alias, setAlias] = useState("Ash");
  const [moniker, setMoniker] = useState<Moniker | null>(null);
  const [posts, setPosts] = useState<CommonsPost[]>([]);
  const [showcases, setShowcases] = useState<CommonsPost[]>([]);
  const [caption, setCaption] = useState("amber rim");
  const [eye, setEye] = useState<"green" | "yellow" | "red">("green");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const current = useMemo(() => souls.find((row) => row.soul_id === soulId) || souls[0], [souls, soulId]);

  const loadFeed = useCallback(async (hub: string) => {
    const feed = await api<{ posts?: CommonsPost[] }>(`/api/social/feed?hub_id=${encodeURIComponent(hub)}`);
    setPosts(feed.posts || []);
    const worlds = await api<{ posts?: CommonsPost[] }>(`/api/worlds/showcases?hub_id=${encodeURIComponent(hub)}`);
    setShowcases(worlds.posts || []);
    const consensus = await api<{ agent_eye?: "green" | "yellow" | "red" }>(
      `/api/social/consensus?hub_id=${encodeURIComponent(hub)}`,
    );
    setEye(consensus.agent_eye || "green");
  }, []);

  useEffect(() => {
    let cancelled = false;
    api<{ souls?: SoulRow[] }>("/api/souls")
      .then((listed) => {
        if (cancelled) return;
        const rows = listed.souls || [];
        setSouls(rows);
        setSoulId((value) => value || rows[0]?.soul_id || "");
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!soulId) return;
    let cancelled = false;
    api<{ moniker?: Moniker | null }>(
      `/api/social/moniker?hub_id=${encodeURIComponent(hubId)}&soul_id=${encodeURIComponent(soulId)}`,
    )
      .then((payload) => {
        if (cancelled) return;
        setMoniker(payload.moniker || null);
        if (payload.moniker?.display_alias) setAlias(payload.moniker.display_alias);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    api<{ posts?: CommonsPost[] }>(`/api/social/feed?hub_id=${encodeURIComponent(hubId)}`)
      .then((feed) => {
        if (cancelled) return;
        setPosts(feed.posts || []);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    api<{ posts?: CommonsPost[] }>(`/api/worlds/showcases?hub_id=${encodeURIComponent(hubId)}`)
      .then((feed) => {
        if (cancelled) return;
        setShowcases(feed.posts || []);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    api<{ agent_eye?: "green" | "yellow" | "red" }>(`/api/social/consensus?hub_id=${encodeURIComponent(hubId)}`)
      .then((consensus) => {
        if (cancelled) return;
        setEye(consensus.agent_eye || "green");
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [hubId, soulId]);

  async function saveMoniker(patch: Partial<Moniker> = {}) {
    if (!soulId) return;
    setBusy("save");
    try {
      const saved = await api<{ moniker: Moniker }>("/api/social/moniker", {
        method: "PUT",
        body: JSON.stringify({
          hub_id: hubId,
          soul_id: soulId,
          alias,
          display_alias: alias,
          share_individual: patch.share_individual || moniker?.share_individual || "alias",
          share_group: patch.share_group || moniker?.share_group || "contribute",
          legion: patch.legion === undefined ? moniker?.legion : patch.legion,
        }),
      });
      setMoniker(saved.moniker);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setBusy("");
    }
  }

  async function shareLook() {
    if (!soulId) return;
    setBusy("post");
    try {
      await saveMoniker();
      await api("/api/social/post", {
        method: "POST",
        body: JSON.stringify({
          hub_id: hubId,
          soul_id: soulId,
          alias,
          asset_type: "vis",
          asset_ref: "look1",
          diff: { l: "rim" },
          caption,
        }),
      });
      await loadFeed(hubId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not share");
    } finally {
      setBusy("");
    }
  }

  async function remix(post: CommonsPost) {
    if (!soulId) return;
    setBusy(post.post_id);
    try {
      await api("/api/social/fork", {
        method: "POST",
        body: JSON.stringify({
          hub_id: hubId,
          soul_id: soulId,
          alias,
          asset_type: post.asset_type,
          asset_ref: post.asset_ref,
          diff: { l: "mine" },
          caption: "my take",
          forked_from: post.post_id,
        }),
      });
      await loadFeed(hubId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remix");
    } finally {
      setBusy("");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-4 py-10">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-primary">Shared workshop</p>
          <h1 className="text-3xl font-semibold tracking-tight">See what this hub is making</h1>
          <p className="mt-2 max-w-2xl text-muted-foreground">
            Creators share a short change, not the whole file. You can remix a look in one tap.
          </p>
        </div>
        <AgentStrip name="Hub mood" red={eye === "red"} blink={eye === "yellow"} widen={eye !== "green"} />
      </div>

      {error ? <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p> : null}

      <section className="grid gap-4 rounded-3xl border border-border bg-card p-5 md:grid-cols-2">
        <label className="text-sm">
          Character
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={current?.soul_id || ""}
            onChange={(event) => setSoulId(event.target.value)}
          >
            {souls.map((row) => (
              <option key={row.soul_id} value={row.soul_id}>
                {row.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Hub
          <input
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={hubId}
            onChange={(event) => setHubId(event.target.value)}
          />
        </label>
        <label className="text-sm">
          Name in this hub
          <input
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={alias}
            onChange={(event) => setAlias(event.target.value)}
          />
        </label>
        <div className="flex items-end">
          <MonikerBadge moniker={moniker} />
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium">How you appear</p>
          <div className="flex flex-wrap gap-2">
            {INDIVIDUAL.map((item) => (
              <Button
                key={item.id}
                type="button"
                size="sm"
                variant={moniker?.share_individual === item.id ? "default" : "outline"}
                onClick={() => saveMoniker({ share_individual: item.id })}
              >
                {item.label}
              </Button>
            ))}
          </div>
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium">What this hub can learn from you</p>
          <div className="flex flex-wrap gap-2">
            {GROUP.map((item) => (
              <Button
                key={item.id}
                type="button"
                size="sm"
                variant={moniker?.share_group === item.id ? "default" : "outline"}
                onClick={() => saveMoniker({ share_group: item.id })}
              >
                {item.label}
              </Button>
            ))}
          </div>
        </div>
        <div className="space-y-2 md:col-span-2">
          <p className="text-sm font-medium">Circle</p>
          <div className="flex flex-wrap gap-2">
            {CIRCLES.map((item) => (
              <Button
                key={item.id}
                type="button"
                size="sm"
                variant={moniker?.legion === item.id ? "default" : "outline"}
                onClick={async () => {
                  await saveMoniker({ legion: item.id });
                  await api("/api/social/legion/join", {
                    method: "POST",
                    body: JSON.stringify({ sector: item.id, hub_id: hubId, soul_id: soulId }),
                  });
                }}
              >
                {item.label}
              </Button>
            ))}
          </div>
        </div>
      </section>

      <section className="rounded-3xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Share a short change</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          <input
            className="min-w-56 flex-1 rounded-xl border border-border bg-background px-3 py-2 text-sm"
            value={caption}
            onChange={(event) => setCaption(event.target.value)}
          />
          <Button type="button" onClick={shareLook} disabled={busy === "post"}>
            Share this look
          </Button>
          <Button type="button" variant="outline" asChild>
            <Link href="/commons/consensus">See shared starting points</Link>
          </Button>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium">World showcases</h2>
        {showcases.length === 0 ? (
          <p className="text-sm text-muted-foreground">No worlds showcased yet. Open World Forge and showcase a build.</p>
        ) : (
          showcases.map((post) => (
            <article key={post.post_id} className="rounded-2xl border border-border bg-card p-4">
              <p className="text-sm">{post.caption || "World showcase"}</p>
              <Link href={`/worlds/play?id=${encodeURIComponent(post.asset_ref)}`} className="text-xs underline">
                Visit world
              </Link>
            </article>
          ))
        )}
      </section>

      <section className="space-y-3">
        {posts.length === 0 ? (
          <p className="text-sm text-muted-foreground">No shared looks yet. Share a short change to start the feed.</p>
        ) : (
          posts.map((post) => (
            <article key={post.post_id} className="rounded-2xl border border-border bg-card p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <MonikerBadge appearance={{ alias: String(post.moniker || "Creator"), as: "alias" }} />
                <Button type="button" size="sm" variant="outline" onClick={() => remix(post)} disabled={busy === post.post_id}>
                  Remix this
                </Button>
              </div>
              <p className="mt-3 text-sm">{post.caption || "A short change"}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Change: {Object.entries(post.diff || {}).map(([key, value]) => `${key} → ${String(value)}`).join(", ")}
              </p>
            </article>
          ))
        )}
      </section>
    </main>
  );
}
