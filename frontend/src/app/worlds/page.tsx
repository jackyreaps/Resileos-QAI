"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";

import { WorldBuilderModal } from "@/components/worlds/WorldBuilderModal";
import { WorldCover } from "@/components/worlds/WorldCover";
import { WorldsMiniWindow } from "@/components/worlds/WorldsMiniWindow";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { stateChange } from "@/lib/overlay/bus";
import {
  GENRE_LABELS,
  integrityLabel,
  shareUrl,
  type WorldCard,
  type WorldGenre,
} from "@/lib/worlds";

type SoulRow = { soul_id: string; name: string };

function WorldsLobby() {
  const params = useSearchParams();
  const router = useRouter();
  const [worlds, setWorlds] = useState<WorldCard[]>([]);
  const [mine, setMine] = useState<Array<{ manifest?: { world_id?: string; title?: string } }>>([]);
  const [souls, setSouls] = useState<SoulRow[]>([]);
  const [soulId, setSoulId] = useState("");
  const [query, setQuery] = useState("");
  const [genre, setGenre] = useState(params.get("genre") || "");
  const [sort, setSort] = useState("rank");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [builderOpen, setBuilderOpen] = useState(params.get("build") === "1");
  const [copied, setCopied] = useState("");
  const [reloadTick, setReloadTick] = useState(0);
  const showMine = params.get("mine") === "1";

  const ownerId = soulId || "anon";
  const ownerHandle = souls.find((row) => row.soul_id === soulId)?.name || "player";

  useEffect(() => {
    let cancelled = false;
    const search = new URLSearchParams();
    if (query) search.set("q", query);
    if (genre) search.set("genre", genre);
    if (sort) search.set("sort", sort);
    api<{ worlds: WorldCard[] }>(`/api/worlds/directory?${search.toString()}`)
      .then((listed) => {
        if (cancelled) return;
        setWorlds(listed.worlds || []);
        setError("");
        setLoading(false);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message || "Could not load worlds.");
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [genre, query, reloadTick, sort]);

  useEffect(() => {
    api<{ souls?: SoulRow[] }>("/api/souls")
      .then((listed) => {
        const rows = listed.souls || [];
        setSouls(rows);
        setSoulId((value) => value || rows[0]?.soul_id || "");
      })
      .catch(() => {
        setSouls([]);
      });
  }, []);

  useEffect(() => {
    if (!showMine) return;
    api<{ worlds: Array<{ manifest?: { world_id?: string; title?: string } }> }>(
      `/api/worlds/mine?owner_id=${encodeURIComponent(ownerId)}`,
    )
      .then((payload) => setMine(payload.worlds || []))
      .catch(() => setMine([]));
  }, [ownerId, showMine]);

  const filtered = useMemo(() => worlds, [worlds]);

  async function enterWorld(worldId: string) {
    setBusy(worldId);
    try {
      const session = await api<{ session_id: string }>(`/api/worlds/${encodeURIComponent(worldId)}/enter`, {
        method: "POST",
        body: JSON.stringify({ player_id: ownerId, soul_id: soulId }),
      });
      stateChange(soulId || "worlds", "world_enter", "Entered world");
      router.push(`/worlds/play?id=${encodeURIComponent(worldId)}&session=${encodeURIComponent(session.session_id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not enter that world.");
    } finally {
      setBusy("");
    }
  }

  async function forkWorld(worldId: string) {
    setBusy(`fork-${worldId}`);
    try {
      const fork = await api<{ world_id: string }>(`/api/worlds/${encodeURIComponent(worldId)}/fork`, {
        method: "POST",
        body: JSON.stringify({ owner_id: ownerId, owner_handle: ownerHandle }),
      });
      setCopied(`Forked ${fork.world_id}`);
      setReloadTick((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not fork that world.");
    } finally {
      setBusy("");
    }
  }

  async function copyShare(worldId: string) {
    const url = shareUrl(worldId);
    try {
      await navigator.clipboard.writeText(url);
      setCopied("Share link copied");
    } catch {
      setCopied(url);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">World Forge & Social</h1>
          <p className="mt-2 max-w-2xl text-muted-foreground">
            Enter a public world with your Soul, or fork a build into your workspace. Rankings use verified quest
            clears, remixes, and structural integrity.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={() => setBuilderOpen(true)}>
            Build a world
          </Button>
          <Link href="/worlds?mine=1" className="inline-flex h-10 items-center rounded-full border border-border px-4 text-sm">
            My remixes
          </Link>
        </div>
      </header>

      <section className="grid gap-3 rounded-2xl border border-border bg-card p-4 md:grid-cols-[minmax(0,1fr)_12rem_10rem_12rem]">
        <label className="text-sm">
          Search
          <input
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={query}
            placeholder="Title, creator, or genre"
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <label className="text-sm">
          Genre
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={genre}
            onChange={(event) => setGenre(event.target.value)}
          >
            <option value="">All genres</option>
            {Object.entries(GENRE_LABELS).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Sort
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={sort}
            onChange={(event) => setSort(event.target.value)}
          >
            <option value="rank">Popularity</option>
            <option value="integrity">Integrity</option>
            <option value="clears">Verified clears</option>
            <option value="remixes">Remixes</option>
          </select>
        </label>
        <label className="text-sm">
          Active Soul
          <select
            className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
            value={soulId}
            onChange={(event) => setSoulId(event.target.value)}
          >
            {souls.length === 0 ? <option value="">No Soul yet</option> : null}
            {souls.map((soul) => (
              <option key={soul.soul_id} value={soul.soul_id}>
                {soul.name}
              </option>
            ))}
          </select>
        </label>
      </section>

      <WorldsMiniWindow />

      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      {copied ? <p className="text-sm text-muted-foreground">{copied}</p> : null}
      {loading ? <p className="text-sm text-muted-foreground">Loading worlds…</p> : null}
      {!loading && filtered.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-border p-6 text-sm text-muted-foreground">
          No worlds match that search. Build one, or clear the filters.
        </p>
      ) : null}

      {showMine ? (
        <section className="rounded-2xl border border-border bg-card p-4">
          <h2 className="text-lg font-medium">My remixes</h2>
          {mine.length === 0 ? <p className="mt-2 text-sm text-muted-foreground">No forks or published worlds yet.</p> : null}
          <ul className="mt-3 space-y-2">
            {mine.map((row) => (
              <li key={row.manifest?.world_id} className="text-sm">
                {row.manifest?.title} · {row.manifest?.world_id}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="grid gap-4 md:grid-cols-2">
        {filtered.map((world) => (
          <article key={world.world_id} className="overflow-hidden rounded-2xl border border-border bg-card">
            <WorldCover recipeId={world.cover_recipe_id} title={world.title} />
            <div className="space-y-3 p-4">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded-full bg-muted px-2 py-1">{GENRE_LABELS[world.genre as WorldGenre]}</span>
                <span className="rounded-full bg-muted px-2 py-1">{integrityLabel(world.metrics)}</span>
                {world.forked_from_world_id ? (
                  <span className="rounded-full bg-muted px-2 py-1">Remix of {world.forked_from_world_id}</span>
                ) : null}
              </div>
              <h2 className="text-xl font-medium">{world.title}</h2>
              <p className="text-sm text-muted-foreground">{world.summary}</p>
              <p className="text-xs text-muted-foreground">
                by {world.creator_handle} · {world.metrics.verified_quest_clears} verified clears ·{" "}
                {world.metrics.fork_remix_count} remixes · {world.likes || 0} likes · {world.quest_count} quests
              </p>
              <div className="flex flex-wrap gap-2">
                <Button type="button" disabled={Boolean(busy)} onClick={() => enterWorld(world.world_id)}>
                  Enter with My Soul
                </Button>
                <Button type="button" variant="outline" disabled={Boolean(busy)} onClick={() => forkWorld(world.world_id)}>
                  Fork & Remix
                </Button>
                <Button type="button" variant="ghost" onClick={() => copyShare(world.world_id)}>
                  Share
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  disabled={Boolean(busy)}
                  onClick={() => {
                    setBusy(`like-${world.world_id}`);
                    api(`/api/worlds/${encodeURIComponent(world.world_id)}/like`, {
                      method: "POST",
                      body: JSON.stringify({ soul_id: soulId }),
                    })
                      .then(() => {
                        setCopied("Liked");
                        setReloadTick((value) => value + 1);
                      })
                      .catch((err: Error) => setError(err.message))
                      .finally(() => setBusy(""));
                  }}
                >
                  {busy === `like-${world.world_id}` ? "Liking…" : "Like"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  disabled={Boolean(busy)}
                  onClick={() => {
                    setBusy(`showcase-${world.world_id}`);
                    api<{ post_id?: string }>(`/api/worlds/${encodeURIComponent(world.world_id)}/showcase`, {
                      method: "POST",
                      body: JSON.stringify({ soul_id: soulId, hub_id: "studio" }),
                    })
                      .then(() => setCopied("Showcased in Commons"))
                      .catch((err: Error) => setError(err.message))
                      .finally(() => setBusy(""));
                  }}
                >
                  {busy === `showcase-${world.world_id}` ? "Showcasing…" : "Showcase"}
                </Button>
              </div>
            </div>
          </article>
        ))}
      </section>

      <WorldBuilderModal
        key={builderOpen ? `builder-${ownerId}` : "builder-closed"}
        open={builderOpen}
        onClose={() => setBuilderOpen(false)}
        ownerId={ownerId}
        ownerHandle={ownerHandle}
        onPublished={() => {
          setReloadTick((value) => value + 1);
        }}
      />
    </main>
  );
}

export default function WorldsPage() {
  return (
    <Suspense fallback={<main className="px-4 py-8 text-sm text-muted-foreground">Loading World Forge…</main>}>
      <WorldsLobby />
    </Suspense>
  );
}
