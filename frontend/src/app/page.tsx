"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { HomeFooter } from "@/components/home-footer";
import { HomePulse } from "@/components/home-pulse";
import { Button } from "@/components/ui/button";
import { PROJECTS } from "@/lib/spatial/routes";

export default function HomePage() {
  const router = useRouter();
  return (
    <>
      <main className="mx-auto flex w-full max-w-6xl flex-col gap-12 px-4 py-10">
        <section className="grid gap-8 lg:grid-cols-[1.2fr_0.8fr] lg:items-center">
          <div className="space-y-5">
            <p className="text-sm font-medium text-primary">One space, many rooms</p>
            <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">Pick a project. Zoom in. Talk to a Soul.</h1>
            <p className="max-w-xl text-lg text-muted-foreground">
              Each dot is a project. Tap one to open it. Pinch or use the zoom bar to move closer. Chat still answers from saved facts and says when it does not know.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button asChild>
                <Link href="/souls">Talk to a Soul</Link>
              </Button>
              <Button asChild variant="outline">
                <Link href="/chat">Open Chat</Link>
              </Button>
            </div>
          </div>
          <div className="rounded-3xl border border-border bg-card/80 p-5 shadow-sm">
            <h2 className="mb-4 text-sm font-medium">Live sample world</h2>
            <HomePulse />
          </div>
        </section>

        <section aria-label="All projects" className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-2xl font-semibold">All projects</h2>
            <Link href="/projects" className="text-sm text-primary underline">
              Open the grid
            </Link>
          </div>
          <div className="grid grid-cols-3 gap-6 sm:grid-cols-4 md:grid-cols-6">
            {PROJECTS.map((project) => (
              <button
                key={project.id}
                type="button"
                onClick={() => router.push("/projects")}
                className="flex flex-col items-center gap-2"
              >
                <span className="h-4 w-4 rounded-full bg-primary shadow-[0_0_0_6px_rgba(26,115,232,0.15)]" />
                <span className="text-xs text-muted-foreground">{project.name}</span>
              </button>
            ))}
          </div>
        </section>
      </main>
      <HomeFooter />
    </>
  );
}
