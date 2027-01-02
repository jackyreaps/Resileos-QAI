"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import gsap from "gsap";

import { Button } from "@/components/ui/button";
import { LiquidSurface } from "@/components/visual/LiquidSurface";
import { api, sessionUrl } from "@/lib/api";
import { askSample } from "@/lib/ai";
import { learningToast } from "@/lib/overlay/bus";

type Mode = "crawl" | "derive" | "abstain";

const MODES: Record<Mode, { status: string; copy: string; nodes: string[] }> = {
  crawl: {
    status: "UNVERIFIED",
    copy: "Paste a public URL. The live probe reads one page and leaves unchecked claims in quarantine.",
    nodes: ["Crawl"],
  },
  derive: {
    status: "ACCEPTED",
    copy: "Alice works at Acme, and Acme is in Seattle. The sample world follows only stored facts.",
    nodes: ["Alice", "Acme", "Seattle"],
  },
  abstain: {
    status: "ABSTAINED",
    copy: "Unobtainium has no saved boiling point. The answer stays empty.",
    nodes: ["Unknown"],
  },
};

export function LiveProbeSandbox() {
  const [mode, setMode] = useState<Mode>("derive");
  const [url, setUrl] = useState("");
  const [remaining, setRemaining] = useState<number | null>(null);
  const [status, setStatus] = useState(MODES.derive.status);
  const [copy, setCopy] = useState(MODES.derive.copy);
  const [hops, setHops] = useState<string[]>([]);
  const [world, setWorld] = useState("Reading the live sample world…");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const stage = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api<{ remaining?: number }>(sessionUrl("demo/crawl"))
      .then((data) => setRemaining(typeof data.remaining === "number" ? data.remaining : null))
      .catch(() => setRemaining(null));
    api<{ facts?: number; verified_truths?: number; latency_ms?: number }>(sessionUrl("demo/world-status"))
      .then((data) => setWorld(`${data.facts ?? "—"} facts · ${data.verified_truths ?? "—"} checked truths · ${data.latency_ms ?? "—"} ms`))
      .catch(() => setWorld("Live counters are unavailable. The sample questions still work."));
  }, []);

  useEffect(() => {
    if (!stage.current) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const ctx = gsap.context(() => {
      gsap.fromTo("[data-probe-node]", { y: 10, opacity: 0.4 }, { y: 0, opacity: 1, stagger: 0.08, duration: 0.35 });
    }, stage);
    return () => ctx.revert();
  }, [mode, hops]);

  function paint(next: Mode) {
    setMode(next);
    setStatus(MODES[next].status);
    setCopy(MODES[next].copy);
    setHops([]);
  }

  async function runCrawl(event: React.FormEvent) {
    event.preventDefault();
    const target = url.trim();
    if (!target) return;
    setBusy(true);
    setError("");
    try {
      const data = await api<{ status?: string; remaining?: number; hops?: Array<{ hop?: number; label?: string }>; detail?: string }>(
        sessionUrl("demo/crawl"),
        { method: "POST", body: JSON.stringify({ url: target }) },
      );
      setRemaining(typeof data.remaining === "number" ? data.remaining : remaining);
      setStatus(String(data.status || "UNVERIFIED"));
      setCopy(data.detail || "Read that page without saving it.");
      setHops((data.hops || []).map((hop) => `Hop ${hop.hop}: ${hop.label || "read"}`));
      setMode("crawl");
      learningToast("Page checked", "Unchecked claims stay marked as unchecked.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The live probe is unavailable.");
    } finally {
      setBusy(false);
    }
  }

  async function runDerive() {
    setBusy(true);
    setError("");
    try {
      const text = await askSample("Where is the company Alice works at located?");
      paint("derive");
      setCopy(text || MODES.derive.copy);
    } catch (err) {
      paint("derive");
      setError(err instanceof Error ? err.message : "Sample derive is unavailable.");
    } finally {
      setBusy(false);
    }
  }

  async function runAbstain() {
    setBusy(true);
    setError("");
    try {
      const text = await askSample("What is the boiling point of unobtainium?");
      paint("abstain");
      setCopy(text || MODES.abstain.copy);
      setStatus("ABSTAINED");
    } catch (err) {
      paint("abstain");
      setError(err instanceof Error ? err.message : "Abstain check is unavailable.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <LiquidSurface className="bg-card/80 p-5 text-foreground">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">Live web-to-fact sandbox</h2>
          <p className="mt-1 text-sm text-muted-foreground">Three probes: read a page, follow a stored path, or watch an unknown stay empty.</p>
        </div>
        <p className="text-xs text-muted-foreground">{world}</p>
      </div>
      <div className="mt-4 flex flex-wrap gap-2" role="tablist" aria-label="Probe modes">
        {(["crawl", "derive", "abstain"] as Mode[]).map((item) => (
          <button
            key={item}
            type="button"
            role="tab"
            aria-selected={mode === item}
            className={`rounded-full px-3 py-1.5 text-sm ${mode === item ? "bg-primary text-primary-foreground" : "bg-muted"}`}
            onClick={() => {
              if (item === "derive") void runDerive();
              else if (item === "abstain") void runAbstain();
              else paint("crawl");
            }}
          >
            {item === "crawl" ? "Crawl URL" : item === "derive" ? "Derive path" : "Abstain check"}
          </button>
        ))}
      </div>
      <form className="mt-4 flex flex-col gap-2 sm:flex-row" onSubmit={runCrawl}>
        <input
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          type="url"
          placeholder="Paste a public URL"
          aria-label="Paste a URL for a live probe"
          className="h-11 flex-1 rounded-full border border-border bg-background px-4 text-sm"
        />
        <Button type="submit" disabled={busy}>
          {busy ? "Checking…" : "Probe"}
        </Button>
      </form>
      <p className="mt-2 text-xs text-muted-foreground">
        {remaining == null ? "Signed-out visitors can try a few live URL probes." : `${remaining} live probe${remaining === 1 ? "" : "s"} left today.`}{" "}
        Unchecked page claims stay quarantined.
      </p>
      <div ref={stage} className="mt-4 rounded-2xl border border-border bg-background/70 p-4">
        <div className="flex flex-wrap gap-2">
          {MODES[mode].nodes.map((node) => (
            <span key={node} data-probe-node className="rounded-full bg-muted px-3 py-1 text-sm">
              {node}
            </span>
          ))}
        </div>
        <p className="mt-3 text-sm">
          <span className="mr-2 rounded-full bg-muted px-2 py-0.5 text-xs">{status}</span>
          {copy}
        </p>
        {hops.length ? (
          <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
            {hops.map((hop) => (
              <li key={hop}>{hop}</li>
            ))}
          </ul>
        ) : null}
        {error ? (
          <p className="mt-2 text-sm text-red-600">
            {error}{" "}
            <button type="button" className="underline" onClick={() => setError("")}>
              Dismiss
            </button>
          </p>
        ) : null}
      </div>
      <div className="mt-4 flex flex-wrap gap-3 text-sm">
        <Link href="/chat" className="text-primary underline">
          Try the sample questions
        </Link>
        <Link href="/chat" className="text-primary underline">
          Export a demo memory file
        </Link>
      </div>
    </LiquidSurface>
  );
}
