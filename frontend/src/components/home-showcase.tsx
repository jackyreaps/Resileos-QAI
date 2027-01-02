"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";
import { AgentEye } from "@/components/characters/AgentEye";
import { HomeFooter } from "@/components/home-footer";
import { HomePulse } from "@/components/home-pulse";
import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { CapabilityMarquee } from "@/components/home/CapabilityMarquee";
import { LiveProbeSandbox } from "@/components/home/LiveProbeSandbox";
import { PulseLottie } from "@/components/visual/PulseLottie";
import { ReliabilityDock } from "@/components/reliability/ReliabilityDock";
import { SpatialCanvas } from "@/components/spatial/SpatialCanvas";
import { WorldsHubMount } from "@/components/worlds/WorldsHubMount";
import { APPS } from "@/lib/apps";
import { LazyHeroScene } from "@/components/visual/LazyHeroScene";
import { LiquidSurface } from "@/components/visual/LiquidSurface";
import { MeshBackdrop } from "@/components/visual/MeshBackdrop";
import { Button } from "@/components/ui/button";
import { capabilitiesByGroup } from "@/lib/capabilities";
import { PROJECTS } from "@/lib/spatial/routes";

const LEVELS = [
  { href: "/", label: "All rooms", copy: "See the whole map." },
  { href: "/projects", label: "A project", copy: "Open one room." },
  { href: "/souls", label: "Souls", copy: "Pick who to talk to." },
  { href: "/souls", label: "Talk", copy: "Speak or type." },
  { href: "/studio", label: "A tool", copy: "Make or inspect." },
  { href: "/game", label: "Play", copy: "Walk a small world." },
];

export function HomeShowcase() {
  const router = useRouter();
  const [level, setLevel] = useState(0);
  const groups = capabilitiesByGroup();

  useEffect(() => {
    const routes: Record<string, string> = {
      titanos: "/how-it-works#titanos",
      structure: "/kin#structure",
      bench: "/how-it-works#bench",
      time: "/how-it-works#time",
      senses: "/how-it-works#senses",
      experimental: "/how-it-works#experimental",
      "demi-gods": "/kin#demi-gods",
      roadmap: "/how-it-works#roadmap",
      pricing: "/pricing#pricing",
      start: "/pricing#start",
      capable: "/how-it-works#capable",
      kin: "/kin#kin",
      studio: "/kin#studio",
      pantheon: "/kin#pantheon",
      patrons: "/kin",
      quickstart: "/how-it-works#quickstart",
      faq: "/how-it-works#faq",
      rslz: "/how-it-works#rslz",
      security: "/how-it-works#security",
      economics: "/how-it-works#economics",
    };
    const id = window.location.hash.slice(1);
    if (routes[id]) window.location.replace(routes[id]);
  }, []);

  return (
    <>
      <section className="relative overflow-hidden">
        <MeshBackdrop colors={["#1e1b4b", "#312e81", "#0b1220", "#7c3aed"]} speed={0.22} className="pointer-events-none absolute inset-0" />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-black/20 via-black/35 to-[var(--background)]" />
        <div className="relative mx-auto grid w-full max-w-6xl gap-10 px-4 py-16 lg:grid-cols-[1.15fr_0.85fr] lg:items-center">
          <div className="space-y-6 text-white">
            <p className="flex items-center gap-2 text-sm font-medium text-sky-200">
              <PulseLottie label="Live workspace" />
              Souls that learn. Worlds you can enter. Work you can check.
            </p>
            <h1 className="text-4xl font-semibold tracking-tight sm:text-6xl">A living workspace, not a search box.</h1>
            <p className="max-w-xl text-lg text-slate-100/90">
              Talk with a Soul, train it in the Academy, build pictures and worlds, and let agents take careful steps.
              When you need to trust an answer, a receipt is there. That check is a support, not the whole product.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button asChild>
                <Link
                  href="/chat"
                  onClick={(event) => {
                    event.preventDefault();
                    window.location.assign("/chat");
                  }}
                >
                  Open Chat
                </Link>
              </Button>
              <Button asChild variant="outline" className="border-white/30 bg-white/10 text-white hover:bg-white/20">
                <Link href="/souls">Talk to a Soul</Link>
              </Button>
              <Button asChild variant="outline" className="border-white/30 bg-white/10 text-white hover:bg-white/20">
                <Link href="/everything">See everything it can do</Link>
              </Button>
            </div>
          </div>
          <LiquidSurface className="bg-black/25 p-6 text-white shadow-2xl">
            <LazyHeroScene />
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <AgentEye />
                <span className="text-sm">Watching this room</span>
              </div>
              <MedallionAvatar state="idle" micLevel={0} size={72} label="Soul medallion" />
            </div>
            <div className="mt-6 grid max-h-72 gap-3 overflow-auto sm:grid-cols-2">
              {PROJECTS.slice(0, 4).map((project) => (
                <button
                  key={project.id}
                  type="button"
                  onClick={() => router.push(project.href)}
                  className="rounded-2xl border border-white/10 bg-white/5 p-3 text-left hover:bg-white/10"
                >
                  <div className="text-sm font-medium">{project.name}</div>
                  <p className="mt-1 text-[11px] text-slate-200">{project.blurb}</p>
                </button>
              ))}
            </div>
            <p className="mt-4 text-xs text-slate-200/80">Each room below is a live window. Open it in place, or go into the full app.</p>
          </LiquidSurface>
        </div>
      </section>

      <main className="mx-auto flex w-full max-w-6xl flex-col gap-14 px-4 py-12">
        <section className="space-y-4">
          <h2 className="text-2xl font-semibold">Move through the living map</h2>
          <p className="text-sm text-muted-foreground">Souls, hubs, rooms, and the sample world sit in one space. Drag, zoom, and fly.</p>
          <Suspense fallback={<p className="text-sm text-muted-foreground">Opening the living map…</p>}>
            <SpatialCanvas />
          </Suspense>
          <WorldsHubMount />
        </section>

        <section className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-2xl font-semibold">Zoom in until the work is close</h2>
              <p className="mt-1 text-sm text-muted-foreground">The same space, six distances. Nothing disappears. You just see more of it.</p>
            </div>
            <Link href="/projects" className="text-sm text-primary underline">
              Open the map
            </Link>
          </div>
          <div className="flex flex-wrap gap-2">
            {LEVELS.map((item, index) => (
              <button
                key={item.label}
                type="button"
                onClick={() => setLevel(index)}
                className={`rounded-full px-3 py-1.5 text-sm ${level === index ? "bg-primary text-primary-foreground" : "bg-muted"}`}
              >
                {item.label}
              </button>
            ))}
          </div>
          <div className="rounded-3xl border border-border bg-card p-6">
            <p className="text-lg font-medium">{LEVELS[level].label}</p>
            <p className="mt-1 text-sm text-muted-foreground">{LEVELS[level].copy}</p>
            <Button asChild className="mt-4">
              <Link href={LEVELS[level].href}>Go there</Link>
            </Button>
          </div>
        </section>

        <CapabilityMarquee />
        <LiveProbeSandbox />

        <section className="below-fold space-y-4">
          <ReliabilityDock />
          <div className="grid gap-3 sm:grid-cols-3">
            {APPS.filter((app) => app.href === "/compute" || app.href === "/guard" || app.href === "/tuner").map((app) => (
              <Link
                key={app.href}
                href={app.href}
                className="rounded-2xl border border-border bg-card p-4 hover:border-primary/40"
              >
                <div className="font-medium">{app.name}</div>
                <p className="mt-1 text-sm text-muted-foreground">{app.blurb}</p>
              </Link>
            ))}
          </div>
        </section>

        <section className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="rounded-3xl border border-border bg-card p-5">
            <h2 className="text-xl font-semibold">Picture layers you can keep</h2>
            <p className="mt-1 text-sm text-muted-foreground">Studio and Academy paint simple 2D layers. Keep the ones that look right.</p>
            <div className="mt-4">
              <AcademyKonvaLayers />
            </div>
          </div>
          <div className="rounded-3xl border border-border bg-card p-5">
            <h2 className="text-xl font-semibold">Live sample world</h2>
            <p className="mt-1 text-sm text-muted-foreground">A read-only memory you can ask about in Chat.</p>
            <div className="mt-4">
              <HomePulse />
            </div>
            <Button asChild variant="outline" className="mt-4">
              <Link href="/chat">Ask the sample world</Link>
            </Button>
          </div>
        </section>

        <section className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-border bg-card p-5">
          <div>
            <h2 className="text-xl font-semibold">Starter hubs</h2>
            <p className="mt-1 text-sm text-muted-foreground">Open a sample memory, then choose how this hub shares.</p>
          </div>
          <Button asChild variant="outline">
            <Link href="/hubs">Browse sample hubs</Link>
          </Button>
        </section>

        {groups.map(({ group, items }) => (
          <section key={group} className="space-y-4">
            <h2 className="text-2xl font-semibold">{group}</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {items.map((item) => (
                <Link key={item.id} href={item.href} className="rounded-2xl border border-border bg-card p-5 hover:border-primary/40">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-medium">{item.title}</h3>
                    {item.status !== "live" ? (
                      <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] uppercase tracking-wide text-muted-foreground">
                        {item.status === "soon" ? "Coming soon" : "Preview"}
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-2 text-sm text-muted-foreground">{item.blurb}</p>
                </Link>
              ))}
            </div>
          </section>
        ))}
      </main>
      <HomeFooter />
    </>
  );
}
