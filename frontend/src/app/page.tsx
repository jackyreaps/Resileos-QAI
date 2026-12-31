import Link from "next/link";

import { APPS } from "@/lib/apps";
import { HomePulse } from "@/components/home-pulse";
import { ReliabilityDock } from "@/components/reliability/ReliabilityDock";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-16 px-4 py-12">
      <section className="grid gap-8 lg:grid-cols-[1.2fr_0.8fr] lg:items-center">
        <div className="space-y-5">
          <p className="text-sm font-medium text-primary">Everyday verified memory</p>
          <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
            Ask in plain English. Keep the facts you can check.
          </h1>
          <p className="max-w-xl text-lg text-muted-foreground">
            Resileos stores what you save, answers from those facts, and says when it does not know.
            Start with Chat, or open another app from the grid.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button asChild>
              <Link href="/chat">Open Chat</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href="/hubs">Browse sample hubs</Link>
            </Button>
          </div>
        </div>
        <div className="rounded-3xl border border-border bg-card p-5 shadow-sm">
          <h2 className="mb-4 text-sm font-medium">Live sample world</h2>
          <HomePulse />
        </div>
      </section>

      <section className="below-fold">
        <ReliabilityDock />
      </section>

      <section className="below-fold space-y-4">
        <h2 className="text-2xl font-semibold">Resileos Apps</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {APPS.map((app) => (
            <Link
              key={app.href}
              href={app.href}
              className="rounded-2xl border border-border bg-card p-5 transition hover:border-primary/40 hover:shadow-sm"
            >
              <div className="text-lg font-medium">{app.name}</div>
              <p className="mt-1 text-sm text-muted-foreground">{app.blurb}</p>
            </Link>
          ))}
        </div>
      </section>
    </main>
  );
}
