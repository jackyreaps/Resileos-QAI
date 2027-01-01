"use client";

import Link from "next/link";
import { Suspense } from "react";

import { LivingHub } from "@/components/world/LivingHub";
import { SpatialCanvas } from "@/components/spatial/SpatialCanvas";
import { PROJECTS } from "@/lib/spatial/routes";

export default function ProjectsPage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8">
      <header>
        <h1 className="text-3xl font-semibold">Projects</h1>
        <p className="mt-2 text-muted-foreground">Open a card to go closer. Souls is the talk room. Chat is the fact room.</p>
      </header>
      <Suspense fallback={<p className="text-sm text-muted-foreground">Opening the living hub…</p>}>
        <LivingHub />
      </Suspense>
      <Suspense fallback={<p className="text-sm text-muted-foreground">Opening the living map…</p>}>
        <SpatialCanvas />
      </Suspense>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {PROJECTS.map((project) => (
          <Link
            key={project.id}
            href={project.id === "souls" ? "/souls" : project.href}
            className="rounded-2xl border border-border bg-card/90 p-5 transition hover:border-primary/40 hover:shadow-sm"
          >
            <div className="text-lg font-medium">{project.name}</div>
            <p className="mt-1 text-sm text-muted-foreground">{project.blurb}</p>
          </Link>
        ))}
      </div>
    </main>
  );
}
