"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";
import { Aurora } from "@/components/visual/Aurora";
import { LiquidMetalBadge } from "@/components/visual/LiquidMetalBadge";
import { TetherDiorama } from "@/components/dimension/TetherDiorama";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { rememberAcademySession, type TrialsPayload } from "@/lib/chiron";

const ARCHETYPES = [
  { id: "research_guide", label: "Research Guide" },
  { id: "worldbuilder", label: "Worldbuilder" },
  { id: "executive_aide", label: "Executive Aide" },
  { id: "blank_slate", label: "Blank Slate" },
] as const;

type SoulRow = { soul_id: string; name: string; default_tier?: string };

export default function AcademyPage() {
  const router = useRouter();
  const [souls, setSouls] = useState<SoulRow[]>([]);
  const [soulId, setSoulId] = useState("");
  const [payload, setPayload] = useState<TrialsPayload | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const current = useMemo(() => souls.find((row) => row.soul_id === soulId) || souls[0], [souls, soulId]);

  const loadSouls = useCallback(async () => {
    const listed = await api<{ souls?: SoulRow[] }>("/api/souls");
    const rows = listed.souls || [];
    setSouls(rows);
    const academySoul = rows.find((row) => row.default_tier === "2d_articulated") || rows[0];
    setSoulId((value) => value || academySoul?.soul_id || "");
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
    api<TrialsPayload>(`/api/chiron/${encodeURIComponent(soulId)}/trials`)
      .then((data) => {
        if (cancelled) return;
        setPayload(data);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [soulId]);

  async function forge(archetypeId: string) {
    setBusy(archetypeId);
    setError("");
    try {
      const created = await api<SoulRow>("/api/chiron/forge", {
        method: "POST",
        body: JSON.stringify({ archetype_id: archetypeId }),
      });
      await loadSouls();
      setSoulId(created.soul_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not forge that starter.");
    } finally {
      setBusy("");
    }
  }

  async function enterTrial(trialId: string, href: string) {
    if (!soulId) return;
    setBusy(trialId);
    setError("");
    try {
      await api(`/api/chiron/${encodeURIComponent(soulId)}/trials/${encodeURIComponent(trialId)}/start`, { method: "POST" });
      rememberAcademySession(soulId, trialId);
      router.push(href);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start that trial.");
    } finally {
      setBusy("");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Chiron Academy</h1>
          <p className="mt-2 text-muted-foreground">
            Train a Soul through four practice trials. Practice stays separate from your main memory.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a href="/academy/guilds" className="rounded-full border border-border bg-card px-3 py-1 text-xs underline">
            Guilds & Sectors
          </a>
          <div className="rounded-full border border-border bg-card px-3 py-1 text-xs">
            Practice uses a quarter of the usual step cost · sandbox stays on
          </div>
        </div>
      </header>

      <div className="relative h-24 overflow-hidden rounded-2xl">
        <Aurora className="absolute inset-0" />
      </div>
      <LiquidMetalBadge label="Academy practice" />
      <TetherDiorama
        title="Learn this app"
        steps={[
          { id: "room", label: "This room" },
          { id: "step", label: "The next practice step" },
          { id: "reward", label: "A saved stamp" },
        ]}
      />
      {error ? <p className="text-sm text-red-600">{error}</p> : null}

      <section className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Starter Archetype Forge</h2>
        <p className="mt-1 text-sm text-muted-foreground">One click creates a Soul with a simple moving picture body.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {ARCHETYPES.map((item) => (
            <Button key={item.id} type="button" variant="outline" disabled={Boolean(busy)} onClick={() => forge(item.id)}>
              {item.label}
            </Button>
          ))}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-[16rem_minmax(0,1fr)]">
        <aside className="rounded-2xl border border-border bg-card p-4">
          <div className="text-sm font-medium">Active Soul</div>
          <div className="mt-3 flex h-24 items-center justify-center rounded-full bg-muted text-sm">
            {current?.name || "No Soul yet"}
          </div>
          <p className="mt-2 text-xs text-muted-foreground">Picture style: simple moving body</p>
          <div className="mt-3 space-y-2">
            {souls.map((soul) => (
              <button
                key={soul.soul_id}
                type="button"
                className={`block w-full rounded-xl border px-3 py-2 text-left text-sm ${
                  soul.soul_id === current?.soul_id ? "border-primary bg-muted" : "border-border"
                }`}
                onClick={() => setSoulId(soul.soul_id)}
              >
                {soul.name}
              </button>
            ))}
          </div>
        </aside>
        <div className="space-y-4">
          <AcademyKonvaLayers keepCount={payload?.trials.find((row) => row.trial.trial_id === "trial_02_studio_forge")?.progress.objectives_met.length || 0} />
          <ol className="grid gap-3" data-coach="academy-trials">
            {(payload?.trials || []).map((row) => (
              <li key={row.trial.trial_id} className="rounded-2xl border border-border bg-card p-4 shadow-[0_0_0_1px_rgba(212,163,89,0.15)]">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="text-xs text-muted-foreground">Trial {row.trial.order_index}</div>
                    <h3 className="text-lg font-medium">{row.trial.title}</h3>
                    <p className="text-sm text-muted-foreground">{row.trial.subtitle}</p>
                    <p className="mt-1 text-xs">{row.progress.status}</p>
                  </div>
                  <Button
                    type="button"
                    disabled={row.progress.status === "LOCKED" || Boolean(busy) || !soulId}
                    onClick={() => enterTrial(row.trial.trial_id, row.trial.href)}
                  >
                    Start this trial
                  </Button>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>
    </main>
  );
}
