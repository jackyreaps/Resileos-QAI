"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { readAcademySession, trialForPath, type TrialRow, type TrialsPayload } from "@/lib/chiron";
import { trialNoted } from "@/lib/overlay/bus";
import { unlockCodex } from "@/lib/progress/codex";
import { patchEmbodied } from "@/lib/soul/embodied";

export function ChironTrialHudBanner({ surface }: { surface?: "chat" | "studio" | "crawler" | "characters" | "app" }) {
  const [row, setRow] = useState<TrialRow | null>(null);
  const [soulId, setSoulId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const session = readAcademySession();
    const params = new URLSearchParams(window.location.search);
    const trialHint = params.get("trial") || session.trialId;
    let nextSoul = session.soulId;
    if (!nextSoul) {
      const souls = await api<{ souls?: Array<{ soul_id: string }> }>("/api/souls");
      nextSoul = souls.souls?.[0]?.soul_id || "";
    }
    if (!nextSoul) {
      setRow(null);
      return;
    }
    setSoulId(nextSoul);
    const payload = await api<TrialsPayload>(`/api/chiron/${encodeURIComponent(nextSoul)}/trials`);
    const active =
      payload.active ||
      payload.trials.find((item) => item.trial.trial_id === trialHint && item.progress.status !== "LOCKED") ||
      payload.trials.find((item) => item.progress.status === "GRADUATED" && item.trial.trial_id === trialHint) ||
      null;
    if (!active) {
      setRow(null);
      return;
    }
    const pathTrial = trialForPath(window.location.pathname);
    const hinted = payload.trials.find((item) => item.trial.trial_id === (trialHint || pathTrial?.trialId));
    const next = hinted && hinted.progress.status !== "LOCKED" ? hinted : active;
    setRow(next);
    if (next) {
      trialNoted(next.trial.title);
      patchEmbodied({ mood: "speaking", caption: next.trial.subtitle, lookAt: next.trial.href });
      if (next.progress.status === "GRADUATED") {
        unlockCodex("skill:trial");
        if (next.progress.graduation_receipt_hash) unlockCodex("receipt:check");
      }
    }
    // Path decides the trial; surface is kept for older callers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [surface]);

  useEffect(() => {
    let cancelled = false;
    const session = readAcademySession();
    const params = new URLSearchParams(window.location.search);
    const trialHint = params.get("trial") || session.trialId;
    const boot = async () => {
      let nextSoul = session.soulId;
      if (!nextSoul) {
        const souls = await api<{ souls?: Array<{ soul_id: string }> }>("/api/souls");
        nextSoul = souls.souls?.[0]?.soul_id || "";
      }
      if (!nextSoul || cancelled) {
        if (!cancelled) setRow(null);
        return;
      }
      const payload = await api<TrialsPayload>(`/api/chiron/${encodeURIComponent(nextSoul)}/trials`);
      if (cancelled) return;
      setSoulId(nextSoul);
      const active =
        payload.active ||
        payload.trials.find((item) => item.trial.trial_id === trialHint && item.progress.status !== "LOCKED") ||
        payload.trials.find((item) => item.progress.status === "GRADUATED" && item.trial.trial_id === trialHint) ||
        null;
      const pathTrial = trialForPath(window.location.pathname);
      const hinted = payload.trials.find((item) => item.trial.trial_id === (trialHint || pathTrial?.trialId));
      const next = hinted && hinted.progress.status !== "LOCKED" ? hinted : active;
      setRow(next);
      if (next) {
        trialNoted(next.trial.title);
        patchEmbodied({ mood: "speaking", caption: next.trial.subtitle, lookAt: next.trial.href });
      }
    };
    boot().catch((err: Error) => {
      if (!cancelled) setError(err.message);
    });
    return () => {
      cancelled = true;
    };
  }, [surface]);

  async function onChip(chip: string) {
    if (!row || !soulId) return;
    setBusy(true);
    setError("");
    try {
      if (row.progress.status !== "IN_PROGRESS" && row.progress.status !== "GRADUATED") {
        await api(`/api/chiron/${encodeURIComponent(soulId)}/trials/${encodeURIComponent(row.trial.trial_id)}/start`, {
          method: "POST",
        });
      }
      await api(`/api/chiron/${encodeURIComponent(soulId)}/trials/${encodeURIComponent(row.trial.trial_id)}/evaluate`, {
        method: "POST",
        body: JSON.stringify({ action: chip, raw_steps: 1 }),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Trial step failed");
    } finally {
      setBusy(false);
    }
  }

  if (!row) return null;

  const met = new Set(row.progress.objectives_met || []);
  const total = row.trial.objectives.length;
  const done = row.trial.objectives.filter((item) => met.has(item.id)).length;
  const graduated = row.progress.status === "GRADUATED";

  return (
    <div className="border-b border-border bg-accent/40 px-4 py-3">
      <div className="mx-auto flex max-w-7xl flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="text-sm font-medium">{row.trial.title}</div>
            <div className="text-xs text-muted-foreground">
              {done}/{total} Objectives Complete · 0.25x Academy Training Rate · Sandbox Protected
            </div>
          </div>
          <a href="/academy" className="text-xs text-primary underline">
            Back to Academy
          </a>
        </div>
        <ul className="flex flex-wrap gap-2 text-xs">
          {row.trial.objectives.map((item) => (
            <li
              key={item.id}
              className={`rounded-full border px-2 py-1 ${met.has(item.id) ? "border-primary bg-primary/10" : "border-border"}`}
            >
              {met.has(item.id) ? "☑" : "☐"} {item.label}
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          {row.trial.contextual_chips.map((chip) => (
            <Button key={chip} type="button" size="sm" variant="outline" disabled={busy || graduated} onClick={() => onChip(chip)}>
              {chip}
            </Button>
          ))}
        </div>
        {graduated ? (
          <div className="rounded-xl border border-border bg-card p-3 text-sm">
            <div className="font-medium">Soul Graduated · Skill Minted to .rslz</div>
            <div className="mt-1 font-mono text-xs break-all">HMAC-SHA3-256 receipt {row.progress.graduation_receipt_hash}</div>
            <div className="text-xs text-muted-foreground">Checkpoint {row.progress.completed_at_checkpoint}</div>
          </div>
        ) : null}
        {error ? <p className="text-xs text-red-600">{error}</p> : null}
      </div>
    </div>
  );
}
