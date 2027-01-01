"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { SpotlightCard } from "@/components/ui/spotlight-card";
import { PageSkeleton } from "@/components/ui/skeleton";
import { listSouls, type SoulRecord } from "@/lib/souls";

export default function SoulsPage() {
  const [souls, setSouls] = useState<SoulRecord[] | null>(null);
  const [live, setLive] = useState(false);

  useEffect(() => {
    listSouls().then((payload) => {
      setSouls(payload.souls);
      setLive(payload.live);
    });
  }, []);

  if (!souls) return <PageSkeleton label="Loading Souls…" />;

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8">
      <header>
        <h1 className="text-3xl font-semibold">Souls</h1>
        <p className="mt-2 text-muted-foreground">
          Swipe or tap a medallion to talk. {live ? "These Souls came from the live list." : "The live list is offline, so these are local stand-ins."}
        </p>
      </header>
      <div className="flex gap-6 overflow-x-auto pb-4" data-coach="souls-talk">
        {souls.map((soul) => (
          <SpotlightCard key={soul.soul_id} className="min-w-36">
            <Link href={`/souls/${soul.soul_id}`} className="flex flex-col items-center gap-2">
              <MedallionAvatar state="idle" micLevel={0} size={88} label={`Talk to ${soul.name}`} />
              <span className="text-sm font-medium">{soul.name}</span>
              <span className="text-xs text-primary">Talk</span>
            </Link>
          </SpotlightCard>
        ))}
      </div>
    </main>
  );
}
