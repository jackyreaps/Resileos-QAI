"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { AgentEye } from "@/components/characters/AgentEye";
import { Button } from "@/components/ui/button";
import { api, sessionUrl } from "@/lib/api";
import { stateChange, stepDone } from "@/lib/overlay/bus";

type Caps = {
  ffmpeg?: { label?: string; available?: boolean };
  manim?: { label?: string; available?: boolean };
  remotion?: { label?: string; available?: boolean };
  gpu?: { label?: string; available?: boolean };
};

type Job = {
  id: string;
  status: string;
  progress: number;
  label: string;
};

type CinemaResult = {
  status: string;
  artifact_id?: string;
  label?: string;
  cost?: number;
  mix?: Record<string, unknown>;
  evidence?: Record<string, string>;
  scenes?: { id: string }[];
  edit?: { timeline?: { id: string; start: number; end: number }[] };
  capabilities?: Caps;
  reason?: string;
};

export function CinemaToolDock({
  onBuild,
  busy = false,
  compact = false,
}: {
  onBuild?: () => void;
  busy?: boolean;
  compact?: boolean;
}) {
  const [open, setOpen] = useState(!compact);
  const router = useRouter();
  const cinemaHref = (hash: string) => `/studio/cinema#${hash}`;
  function build() {
    if (onBuild) {
      onBuild();
      return;
    }
    router.push("/studio/cinema");
  }
  return (
    <aside className="rounded-2xl border border-border bg-card p-4" data-dock="cinema">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium">Cinema tools</h2>
        {compact ? (
          <button type="button" className="text-xs text-muted-foreground" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
            {open ? "Hide" : "Show"}
          </button>
        ) : null}
      </div>
      {open ? (
        <>
      <p className="mt-2 text-xs text-muted-foreground">
        Timeline, queue, mix, and preview. These same controls sit in the Studio tool dock.
      </p>
      <div className="mt-3 flex flex-col gap-2">
        <Button type="button" onClick={build} disabled={busy}>
          {busy ? "Building…" : "Make sequence"}
        </Button>
        <a className="text-sm text-primary" href={cinemaHref("timeline")}>
          Timeline
        </a>
        <a className="text-sm text-primary" href={cinemaHref("queue")}>
          Render queue
        </a>
        <a className="text-sm text-primary" href={cinemaHref("mix")}>
          Mix
        </a>
        <a className="text-sm text-primary" href={cinemaHref("preview")}>
          Preview
        </a>
      </div>
        </>
      ) : null}
    </aside>
  );
}

export function CinemaStudio() {
  const [prompt, setPrompt] = useState("A verified cinema beat.");
  const [soul, setSoul] = useState("soul:local");
  const [sfxDb, setSfxDb] = useState(-12);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [caps, setCaps] = useState<Caps>({});
  const [jobs, setJobs] = useState<Job[]>([]);
  const [result, setResult] = useState<CinemaResult | null>(null);

  const labels = useMemo(
    () => [caps.ffmpeg?.label, caps.manim?.label, caps.remotion?.label, caps.gpu?.label].filter(Boolean),
    [caps],
  );

  async function refresh() {
    try {
      const status = await api<{ capabilities?: Caps }>(sessionUrl("studio/cinema"));
      setCaps(status.capabilities || {});
      const queue = await api<{ jobs?: Job[] }>(sessionUrl("studio/cinema/queue"));
      setJobs(queue.jobs || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cinema status unavailable");
    }
  }

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api<{ capabilities?: Caps }>(sessionUrl("studio/cinema")),
      api<{ jobs?: Job[] }>(sessionUrl("studio/cinema/queue")),
    ])
      .then(([status, queue]) => {
        if (cancelled) return;
        setCaps(status.capabilities || {});
        setJobs(queue.jobs || []);
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message || "Cinema status unavailable");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function build() {
    setBusy(true);
    setError("");
    stateChange("cinema", "running", "Cinema sequence building");
    try {
      const data = await api<CinemaResult>(sessionUrl("studio/cinema"), {
        method: "POST",
        body: JSON.stringify({
          prompt,
          voice_text: prompt,
          soul_id: soul,
          character_anchor: soul,
          residual_hash: "resid:studio-cinema",
          sfx_db: sfxDb,
        }),
      });
      if (data.status !== "OK") {
        setError(data.reason || "Nothing was made.");
        stateChange("cinema", "abstain", data.reason || "Cinema refused");
        return;
      }
      setResult(data);
      stepDone("cinema", { artifact: data.artifact_id, cost: data.cost });
      stateChange("cinema", "ready", data.label || "Cinema ready");
      await refresh();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Cinema build failed";
      setError(message);
      stateChange("cinema", "abstain", message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <CinemaToolDock onBuild={() => void build()} busy={busy} />
      <div className="min-w-0 space-y-4">
        <section className="rounded-2xl border border-border bg-card p-4">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-semibold">Cinema</h1>
              <p className="mt-1 text-sm text-muted-foreground">
                Four linked beats, a deterministic edit pass, then a voice-first mix. Missing engines stay labeled.
              </p>
            </div>
            <AgentEye widen={busy} red={Boolean(error)} blink={busy} />
          </div>
          <label className="mt-4 block text-sm" htmlFor="cinema-prompt">
            Sequence
          </label>
          <textarea
            id="cinema-prompt"
            className="mt-1 min-h-20 w-full rounded-xl border border-border bg-background p-3 text-sm"
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
          />
          <label className="mt-3 block text-sm" htmlFor="cinema-soul">
            Soul
          </label>
          <input
            id="cinema-soul"
            className="mt-1 w-full rounded-xl border border-border bg-background p-2 text-sm"
            value={soul}
            onChange={(event) => setSoul(event.target.value)}
          />
          <label className="mt-3 block text-sm" htmlFor="cinema-sfx">
            Effects level ({sfxDb} dB)
          </label>
          <input
            id="cinema-sfx"
            type="range"
            min={-18}
            max={-6}
            value={sfxDb}
            onChange={(event) => setSfxDb(Number(event.target.value))}
            className="mt-1 w-full"
          />
          {error ? <p className="mt-3 text-sm text-red-600">{error}</p> : null}
          <ul className="mt-3 space-y-1 text-xs text-muted-foreground">
            {labels.map((label) => (
              <li key={label}>{label}</li>
            ))}
          </ul>
        </section>

        <section id="preview" className="rounded-2xl border border-border bg-card p-4">
          <h2 className="text-sm font-medium">Preview</h2>
          {result?.artifact_id ? (
            <div className="mt-3 space-y-3">
              <video
                className="w-full rounded-xl bg-black"
                controls
                src={sessionUrl(`studio/cinema/preview/${result.artifact_id}`)}
              />
              <audio className="w-full" controls src={sessionUrl(`studio/cinema/mix/${result.artifact_id}`)} />
            </div>
          ) : (
            <p className="mt-2 text-sm text-muted-foreground">Make a sequence to preview frames and the mix.</p>
          )}
        </section>

        <section id="timeline" className="rounded-2xl border border-border bg-card p-4">
          <h2 className="text-sm font-medium">Timeline</h2>
          <div className="mt-3 flex gap-3 overflow-x-auto">
            {(result?.scenes || []).map((scene) => (
              <figure key={scene.id} className="min-w-32 rounded-xl bg-muted p-2">
                {result?.artifact_id ? (
                  <Image
                    alt={scene.id}
                    width={256}
                    height={112}
                    unoptimized
                    className="h-28 w-full rounded-lg object-cover"
                    src={sessionUrl(`studio/cinema/frame/${result.artifact_id}/${scene.id}`)}
                  />
                ) : null}
                <figcaption className="mt-1 text-xs">{scene.id}</figcaption>
              </figure>
            ))}
          </div>
        </section>

        <section id="queue" className="rounded-2xl border border-border bg-card p-4">
          <h2 className="text-sm font-medium">Render queue</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {jobs.length === 0 ? <li className="text-muted-foreground">No jobs yet.</li> : null}
            {jobs.slice(-8).map((job) => (
              <li key={job.id} className="rounded-xl bg-muted p-3">
                <div className="flex justify-between gap-2">
                  <span>{job.id}</span>
                  <span>{job.status}</span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-background">
                  <div className="h-full bg-primary" style={{ width: `${job.progress || 0}%` }} />
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{job.label}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="mix" className="rounded-2xl border border-border bg-card p-4">
          <h2 className="text-sm font-medium">Mix and evidence</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            Voice −6 dB, effects −12 dB (range −18 to −6), music −20 dB ducked under voice. Priority is voice, then effects, then music.
          </p>
          {result?.mix ? (
            <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
              <div className="rounded-xl bg-muted p-3">Voice {String(result.mix.voice_db)} dB</div>
              <div className="rounded-xl bg-muted p-3">Effects {String(result.mix.sfx_db)} dB</div>
              <div className="rounded-xl bg-muted p-3">Music {String(result.mix.music_db)} dB, ducked to {String(result.mix.music_ducked_db)} dB</div>
              <div className="rounded-xl bg-muted p-3">Priority {(result.mix.priority as string[] | undefined)?.join(" → ")}</div>
            </dl>
          ) : null}
          {result?.evidence ? (
            <dl className="mt-3 space-y-2 text-xs">
              <div className="rounded-xl bg-muted p-3 break-all">residual {result.evidence.residual_hash}</div>
              <div className="rounded-xl bg-muted p-3 break-all">scene graph {result.evidence.scene_graph_hash}</div>
              <div className="rounded-xl bg-muted p-3 break-all">render {result.evidence.render_hash}</div>
            </dl>
          ) : null}
        </section>
      </div>
    </div>
  );
}
