"use client";

import { ChironTrialHudBanner } from "@/components/chiron/ChironTrialHudBanner";

const SCROLLS = [
  { id: "scroll-a", title: "Scroll A", provenance: "Rooted archive note" },
  { id: "scroll-b", title: "Scroll B", provenance: "Rooted archive note" },
  { id: "scroll-c", title: "Scroll C", provenance: "Folk retelling" },
];

export default function CrawlerPage() {
  return (
    <div>
      <ChironTrialHudBanner surface="crawler" />
      <main className="mx-auto flex w-full max-w-4xl flex-col gap-6 px-4 py-10">
        <header>
          <h1 className="text-3xl font-semibold">Spectral Crawler</h1>
          <p className="mt-2 text-muted-foreground">
            Read archive scrolls without saving them. Academy trials stay inside a sandbox.
          </p>
        </header>
        <ul className="grid gap-3">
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
