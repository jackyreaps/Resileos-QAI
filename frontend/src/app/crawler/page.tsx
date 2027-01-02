"use client";

import { FormEvent, useEffect, useState } from "react";

import { ChironTrialHudBanner } from "@/components/chiron/ChironTrialHudBanner";
import { Button } from "@/components/ui/button";
import { crawlHttp, fetchSpectralStatus } from "@/lib/reliability";

const SCROLLS = [
  { id: "scroll-a", title: "Scroll A", provenance: "Rooted archive note" },
  { id: "scroll-b", title: "Scroll B", provenance: "Rooted archive note" },
  { id: "scroll-c", title: "Scroll C", provenance: "Folk retelling" },
];

export default function CrawlerPage() {
  const [url, setUrl] = useState("https://example.com");
  const [live, setLive] = useState("Checking spectral routes…");
  const [result, setResult] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetchSpectralStatus()
      .then((status) => {
        if (!cancelled) {
          setLive(status.ok ? `Spectral sidecar is live (${status.routes.length} routes).` : "Spectral sidecar is offline.");
        }
      })
      .catch(() => {
        if (!cancelled) setLive("Spectral routes are not reachable from this page yet.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setResult("Fetching…");
    try {
      const page = await crawlHttp(url);
      setResult(
        `${page.status} · ${page.attestation}${page.reason ? ` · ${page.reason}` : ""}${
          page.content ? ` · ${page.content.slice(0, 180)}` : ""
        }`,
      );
    } catch (err) {
      setResult(err instanceof Error ? err.message : "Crawl failed");
    }
  }

  return (
    <div>
      <ChironTrialHudBanner surface="crawler" />
      <main className="mx-auto flex w-full max-w-4xl flex-col gap-6 px-4 py-10">
        <header>
          <h1 className="text-3xl font-semibold">Archive reader</h1>
          <p className="mt-2 text-muted-foreground">
            Read archive scrolls without saving them. HTTP fetches honor robots.txt, time out, and stay tagged unverified. Academy practice stays in a sandbox.
          </p>
          <p className="mt-2 text-sm text-muted-foreground">{live}</p>
        </header>
        <form onSubmit={onSubmit} className="flex flex-col gap-3 rounded-2xl border border-border bg-card p-4 sm:flex-row">
          <input
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            className="flex-1 rounded-xl border border-border bg-background px-3 py-2 text-sm"
            aria-label="Public URL"
          />
          <Button type="submit">Fetch page</Button>
        </form>
        {result ? <p className="text-sm text-muted-foreground">{result}</p> : null}
        <ul className="grid gap-3" data-coach="crawler-scrolls">
          {SCROLLS.map((scroll) => (
            <li key={scroll.id} className="rounded-2xl border border-border bg-card p-4">
              <div className="font-medium">{scroll.title}</div>
              <div className="text-sm text-muted-foreground">{scroll.provenance}</div>
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}
