"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { rememberAcademySession } from "@/lib/chiron";
import type { CommonsPayload, GuildTrackRow, GuildTracksPayload, SubmitResult } from "@/lib/guilds";
import { commonsNoted } from "@/lib/overlay/bus";

type SoulRow = { soul_id: string; name: string; default_tier?: string };

export default function GuildsPage() {
  const [souls, setSouls] = useState<SoulRow[]>([]);
  const [soulId, setSoulId] = useState("");
  const [payload, setPayload] = useState<GuildTracksPayload | null>(null);
  const [activeSector, setActiveSector] = useState("agent_sdk");
  const [commons, setCommons] = useState<CommonsPayload | null>(null);
  const [diagnostics, setDiagnostics] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const current = useMemo(() => souls.find((row) => row.soul_id === soulId) || souls[0], [souls, soulId]);
  const activeTrack = payload?.tracks.find((row) => row.track.sector === activeSector) || payload?.tracks[0];

  const loadTracks = useCallback(async (nextSoul: string) => {
    if (!nextSoul) return;
    const data = await api<GuildTracksPayload>(`/api/guilds/${encodeURIComponent(nextSoul)}/tracks`);
    setPayload(data);
  }, []);

  const loadCommons = useCallback(async (sector: string) => {
    const data = await api<CommonsPayload>(`/api/sectors/${encodeURIComponent(sector)}/commons`);
    setCommons(data);
    commonsNoted(`Commons for ${sector}`);
  }, []);

  useEffect(() => {
    let cancelled = false;
    api<{ souls?: SoulRow[] }>("/api/souls")
      .then((listed) => {
        if (cancelled) return;
        const rows = listed.souls || [];
        setSouls(rows);
        const academySoul = rows.find((row) => row.default_tier === "2d_articulated") || rows[0];
        setSoulId((value) => value || academySoul?.soul_id || "");
        setError("");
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
    api<GuildTracksPayload>(`/api/guilds/${encodeURIComponent(soulId)}/tracks`)
      .then((data) => {
        if (cancelled) return;
        setPayload(data);
        rememberAcademySession(soulId);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [soulId]);

  useEffect(() => {
    let cancelled = false;
    api<CommonsPayload>(`/api/sectors/${encodeURIComponent(activeSector)}/commons`)
      .then((data) => {
        if (cancelled) return;
        setCommons(data);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [activeSector]);

  async function startBuild(row: GuildTrackRow) {
    if (!soulId) return;
    setBusy(row.track.guild_trial_id);
    setError("");
    try {
      await api(`/api/guilds/${encodeURIComponent(soulId)}/trials/${encodeURIComponent(row.track.guild_trial_id)}/start`, {
        method: "POST",
      });
      rememberAcademySession(soulId, row.track.guild_trial_id);
      setActiveSector(row.track.sector);
      await loadTracks(soulId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start that guild build.");
    } finally {
      setBusy("");
    }
  }

  async function submitBuild(row: GuildTrackRow) {
    if (!soulId) return;
    setBusy(`submit-${row.track.guild_trial_id}`);
    setError("");
    try {
      const result = await api<SubmitResult>(`/api/guilds/${encodeURIComponent(row.track.guild_trial_id)}/submit`, {
        method: "POST",
        body: JSON.stringify({
          soul_id: soulId,
          artifact: row.sample_artifact,
          raw_steps: 4,
          user_id: "academy",
        }),
      });
      setDiagnostics(result.diagnostics || [result.status]);
      await loadTracks(soulId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The artifact audit did not pass.");
    } finally {
      setBusy("");
    }
  }

  async function publishSample(row: GuildTrackRow) {
    if (!soulId) return;
    setBusy(`publish-${row.track.sector}`);
    setError("");
    try {
      await api(`/api/sectors/${encodeURIComponent(row.track.sector)}/commons/publish`, {
        method: "POST",
        body: JSON.stringify({
          soul_id: soulId,
          title: `${row.track.title} kit`,
          rslz_payload: row.sample_artifact,
        }),
      });
      await loadCommons(row.track.sector);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not publish that artifact.");
    } finally {
      setBusy("");
    }
  }

  async function importFork(contributionId: string) {
    if (!soulId) return;
    setBusy(`import-${contributionId}`);
    setError("");
    try {
      await api(`/api/sectors/${encodeURIComponent(activeSector)}/commons/${encodeURIComponent(contributionId)}/import`, {
        method: "POST",
        body: JSON.stringify({ soul_id: soulId }),
      });
      await loadCommons(activeSector);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not import that commons artifact.");
    } finally {
      setBusy("");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-muted-foreground">
            <a href="/academy" className="underline">
              Chiron Academy
            </a>
          </p>
          <h1 className="mt-2 text-3xl font-semibold">Guilds & Sectors</h1>
          <p className="mt-2 text-muted-foreground">
            Build a verified artifact, earn a Guild Master Crest, and share scrubbed kits with the sector commons.
          </p>
        </div>
        <div className="rounded-full border border-border bg-card px-3 py-1 text-xs">
          0.25x Academy Training Rate · Sandbox Protected
        </div>
      </header>

      {error ? <p className="text-sm text-red-600">{error}</p> : null}

      <section className="rounded-2xl border border-border bg-card p-5">
        <div className="text-sm font-medium">Active Soul</div>
        <p className="mt-1 text-sm text-muted-foreground">
          {current?.name || "No Soul yet"} · {payload?.foundational_graduated ? "Foundational trials graduated" : "Finish the four foundational trials first"}
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {souls.map((soul) => (
            <button
              key={soul.soul_id}
              type="button"
              className={`rounded-xl border px-3 py-2 text-sm ${
                soul.soul_id === current?.soul_id ? "border-primary bg-muted" : "border-border"
              }`}
              onClick={() => setSoulId(soul.soul_id)}
            >
              {soul.name}
            </button>
          ))}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        {(payload?.tracks || []).map((row) => (
          <article key={row.track.guild_trial_id} className="rounded-2xl border border-border bg-card p-5">
            <div className="text-xs text-muted-foreground">{row.billing_rate}</div>
            <h2 className="mt-1 text-lg font-medium">{row.track.title}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{row.track.description}</p>
            <p className="mt-2 text-xs">
              {row.progress.status} · {row.community_count} commons artifacts
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {row.track.contextual_chips.map((chip) => (
                <span key={chip} className="rounded-full border border-border px-3 py-1 text-xs">
                  {chip}
                </span>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                type="button"
                disabled={row.progress.status === "LOCKED" || Boolean(busy) || !soulId}
                onClick={() => startBuild(row)}
              >
                Start Guild Build
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={row.progress.status === "LOCKED" || Boolean(busy) || !soulId}
                onClick={() => submitBuild(row)}
              >
                Submit Artifact
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={!row.sector_unlocked || Boolean(busy)}
                onClick={() => {
                  setActiveSector(row.track.sector);
                  void loadCommons(row.track.sector);
                }}
              >
                Enter Sector Commons
              </Button>
            </div>
          </article>
        ))}
      </section>

      <section className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Artifact verification</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Live diagnostics for the latest submit, plus signature, attestation, and strip status on every commons artifact.
        </p>
        {diagnostics.length ? (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm">
            {diagnostics.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm text-muted-foreground">Submit a guild artifact to see the audit.</p>
        )}
        {activeTrack?.sector_unlocked ? (
          <div className="mt-4">
            <Button type="button" variant="outline" disabled={Boolean(busy)} onClick={() => publishSample(activeTrack)}>
              Publish scrubbed kit
            </Button>
          </div>
        ) : null}
      </section>

      <section className="rounded-2xl border border-border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-medium">Sector Commons</h2>
          <div className="flex flex-wrap gap-2">
            {(payload?.tracks || []).map((row) => (
              <Button
                key={row.track.sector}
                type="button"
                size="sm"
                variant={row.track.sector === activeSector ? "default" : "outline"}
                onClick={() => setActiveSector(row.track.sector)}
              >
                {row.track.sector.replace("_", " ")}
              </Button>
            ))}
          </div>
        </div>
        <ul className="mt-4 grid gap-3">
          {(commons?.artifacts || []).map((artifact) => (
            <li key={artifact.contribution_id} className="rounded-xl border border-border p-4">
              <div className="font-medium">{artifact.title}</div>
              <p className="mt-1 text-xs text-muted-foreground">
                Signature {artifact.diagnostics?.signature || "unknown"} · Attestation {artifact.diagnostics?.attestation || artifact.attestation} ·
                Strip {artifact.diagnostics?.strip || artifact.strip_status}
              </p>
              <div className="mt-3">
                <Button type="button" size="sm" disabled={Boolean(busy) || !soulId} onClick={() => importFork(artifact.contribution_id)}>
                  Import .rslz fork
                </Button>
              </div>
            </li>
          ))}
        </ul>
        {commons && commons.artifacts.length === 0 ? (
          <p className="mt-3 text-sm text-muted-foreground">No verified artifacts in this sector yet.</p>
        ) : null}
      </section>
    </main>
  );
}
