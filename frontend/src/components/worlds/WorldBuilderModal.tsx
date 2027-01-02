"use client";

import { useEffect, useMemo, useState } from "react";

import { WorldCover } from "@/components/worlds/WorldCover";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  COVER_RECIPES,
  DRAFT_STORAGE_KEY,
  GENRE_LABELS,
  emptyDraft,
  type WorldDraft,
  type WorldGenre,
} from "@/lib/worlds";

type History = { past: WorldDraft[]; future: WorldDraft[] };

function readStoredDraft(ownerId: string, ownerHandle: string): WorldDraft {
  if (typeof window === "undefined") return emptyDraft(ownerId);
  try {
    const raw = localStorage.getItem(DRAFT_STORAGE_KEY);
    if (!raw) return { ...emptyDraft(ownerId), creator_handle: ownerHandle };
    const parsed = JSON.parse(raw) as WorldDraft;
    return { ...emptyDraft(ownerId), ...parsed, creator_id: ownerId, creator_handle: ownerHandle };
  } catch {
    return emptyDraft(ownerId);
  }
}

export function WorldBuilderModal({
  open,
  onClose,
  onPublished,
  ownerId,
  ownerHandle,
}: {
  open: boolean;
  onClose: () => void;
  onPublished: (worldId: string) => void;
  ownerId: string;
  ownerHandle: string;
}) {
  const [draft, setDraft] = useState<WorldDraft>(() => readStoredDraft(ownerId, ownerHandle));
  const [history, setHistory] = useState<History>({ past: [], future: [] });
  const [brief, setBrief] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [savedAt, setSavedAt] = useState("");

  useEffect(() => {
    if (!open) return;
    const handle = window.setTimeout(() => {
      const next = { ...draft, revision: draft.revision + 1 };
      localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(next));
      setSavedAt(new Date().toLocaleTimeString());
      api("/api/worlds/draft", {
        method: "POST",
        body: JSON.stringify({ ...next, owner_id: ownerId, draft_id: next.draft_id }),
      }).catch(() => {
        /* local autosave still holds the draft if the hub is offline */
      });
    }, 700);
    return () => window.clearTimeout(handle);
  }, [draft, open, ownerId]);

  const canPublish = useMemo(() => draft.title.trim().length > 1 && draft.world_triples.length > 0, [draft]);

  function commit(next: WorldDraft) {
    setHistory((current) => ({ past: [...current.past, draft].slice(-20), future: [] }));
    setDraft(next);
  }

  function undo() {
    setHistory((current) => {
      const previous = current.past[current.past.length - 1];
      if (!previous) return current;
      setDraft(previous);
      return { past: current.past.slice(0, -1), future: [draft, ...current.future] };
    });
  }

  function redo() {
    setHistory((current) => {
      const nxt = current.future[0];
      if (!nxt) return current;
      setDraft(nxt);
      return { past: [...current.past, draft], future: current.future.slice(1) };
    });
  }

  async function assist() {
    setBusy(true);
    setError("");
    try {
      const compiled = await api<WorldDraft & { assist?: { genre_inferred?: string } }>("/api/worlds/assist", {
        method: "POST",
        body: JSON.stringify({ brief, genre: draft.genre, title: draft.title, creator_handle: ownerHandle }),
      });
      commit({
        ...draft,
        title: compiled.title || draft.title,
        summary: compiled.summary || draft.summary,
        genre: (compiled.genre as WorldGenre) || draft.genre,
        cover_recipe_id: compiled.cover_recipe_id || draft.cover_recipe_id,
        world_triples: compiled.world_triples || draft.world_triples,
        quest_triggers: compiled.quest_triggers || draft.quest_triggers,
        recommended_soul_skills: compiled.recommended_soul_skills || [],
      });
      setStatus("Assist compiled locations, lore, and a quest from your brief.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assist failed.");
    } finally {
      setBusy(false);
    }
  }

  async function publish() {
    setBusy(true);
    setError("");
    try {
      const published = await api<{ world_id: string }>("/api/worlds/publish", {
        method: "POST",
        body: JSON.stringify({
          manifest: {
            ...draft,
            world_id: "",
            creator_id: ownerId,
            creator_handle: ownerHandle,
            slug: draft.title.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
          },
          triples: draft.world_triples,
        }),
      });
      localStorage.removeItem(DRAFT_STORAGE_KEY);
      onPublished(published.world_id);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Publish failed.");
    } finally {
      setBusy(false);
    }
  }

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-stretch justify-center bg-black/50 p-0 sm:items-center sm:p-4">
      <div
        role="dialog"
        aria-labelledby="world-builder-title"
        className="flex h-[100dvh] w-full max-w-3xl flex-col overflow-hidden border border-border bg-card shadow-2xl sm:h-auto sm:max-h-[92vh] sm:rounded-3xl"
      >
        <header className="flex items-start justify-between gap-3 border-b border-border px-4 py-3">
          <div>
            <h2 id="world-builder-title" className="text-lg font-semibold">
              World Builder
            </h2>
            <p className="text-xs text-muted-foreground">
              Assemble a world:game pack. Autosave {savedAt ? `· ${savedAt}` : "is on"}.
            </p>
          </div>
          <div className="flex gap-2">
            <Button type="button" variant="outline" size="sm" onClick={undo} disabled={!history.past.length}>
              Undo
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={redo} disabled={!history.future.length}>
              Redo
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={onClose}>
              Close
            </Button>
          </div>
        </header>
        <div className="space-y-4 overflow-auto px-4 py-4">
          {error ? <p className="text-sm text-red-600">{error}</p> : null}
          {status ? <p className="text-sm text-muted-foreground">{status}</p> : null}
          <WorldCover recipeId={draft.cover_recipe_id} title={draft.title || "Untitled world"} />
          <label className="block text-sm">
            Title
            <input
              className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
              value={draft.title}
              onChange={(event) => commit({ ...draft, title: event.target.value })}
            />
          </label>
          <label className="block text-sm">
            Summary
            <textarea
              className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
              rows={3}
              value={draft.summary}
              onChange={(event) => commit({ ...draft, summary: event.target.value })}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              Genre
              <select
                className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
                value={draft.genre}
                onChange={(event) => commit({ ...draft, genre: event.target.value as WorldGenre })}
              >
                {Object.entries(GENRE_LABELS).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Studio backdrop
              <select
                className="mt-1 w-full rounded-xl border border-border bg-background px-3 py-2"
                value={draft.cover_recipe_id}
                onChange={(event) => commit({ ...draft, cover_recipe_id: event.target.value })}
              >
                {COVER_RECIPES.map((recipe) => (
                  <option key={recipe.id} value={recipe.id}>
                    {recipe.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <section className="rounded-2xl border border-border p-3">
            <h3 className="text-sm font-medium">Assist from a brief</h3>
            <p className="mt-1 text-xs text-muted-foreground">
              Compiles locations, lore rules, and a quest with the local world compiler. No outside model is called.
            </p>
            <textarea
              className="mt-2 w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
              rows={2}
              placeholder="A mystery about a bronze seal in the harbor archive"
              value={brief}
              onChange={(event) => setBrief(event.target.value)}
            />
            <Button type="button" className="mt-2" variant="secondary" disabled={busy || !brief.trim()} onClick={assist}>
              Compile brief
            </Button>
          </section>
          <section>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium">Locations and lore rules</h3>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => commit({ ...draft, world_triples: [...draft.world_triples, ["place", "contains", "clue"]] })}
              >
                Add rule
              </Button>
            </div>
            <div className="mt-2 space-y-2">
              {draft.world_triples.map((triple, index) => (
                <div key={`${triple.join("-")}-${index}`} className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {triple.map((cell, cellIndex) => (
                    <input
                      key={cellIndex}
                      className="rounded-xl border border-border bg-background px-3 py-2 text-sm"
                      value={cell}
                      onChange={(event) => {
                        const next = draft.world_triples.map((row, rowIndex) =>
                          rowIndex === index ? row.map((item, i) => (i === cellIndex ? event.target.value : item)) : row,
                        );
                        commit({ ...draft, world_triples: next });
                      }}
                    />
                  ))}
                </div>
              ))}
            </div>
          </section>
          <section>
            <h3 className="text-sm font-medium">Quest win conditions</h3>
            {draft.quest_triggers.map((quest, index) => (
              <div key={quest.trigger_id} className="mt-2 space-y-2 rounded-2xl border border-border p-3">
                <input
                  className="w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
                  value={quest.title}
                  onChange={(event) => {
                    const next = draft.quest_triggers.map((item, i) =>
                      i === index ? { ...item, title: event.target.value } : item,
                    );
                    commit({ ...draft, quest_triggers: next });
                  }}
                />
                <input
                  className="w-full rounded-xl border border-border bg-background px-3 py-2 text-sm"
                  value={quest.required_derivations.join(", ")}
                  onChange={(event) => {
                    const next = draft.quest_triggers.map((item, i) =>
                      i === index
                        ? {
                            ...item,
                            required_derivations: event.target.value
                              .split(",")
                              .map((part) => part.trim())
                              .filter(Boolean),
                          }
                        : item,
                    );
                    commit({ ...draft, quest_triggers: next });
                  }}
                />
              </div>
            ))}
          </section>
        </div>
        <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-3">
          <p className="text-xs text-muted-foreground">Publish runs Styx scrubbing before the world is listed.</p>
          <Button type="button" disabled={!canPublish || busy} onClick={publish}>
            Publish Across Styx
          </Button>
        </footer>
      </div>
    </div>
  );
}
