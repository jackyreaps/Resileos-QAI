"use client";

import { useEffect, useState } from "react";

import { PlayWorld } from "@/components/game/PlayWorld";
import { SoulConversation } from "@/components/souls/SoulConversation";
import { VideoRoom } from "@/components/video/VideoRoom";
import { WorldCanvas } from "@/components/world/WorldCanvas";
import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";
import { VisualRigPanel } from "@/components/studio/VisualRigPanel";
import { resolveSoulId } from "@/lib/soul-id";
import Link from "next/link";

export function SoulTalkRoute({ id, forceText = false }: { id: string; forceText?: boolean }) {
  const [soulId, setSoulId] = useState("");
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setSoulId(resolveSoulId(id)));
    return () => window.cancelAnimationFrame(frame);
  }, [id]);
  if (!soulId) return <p className="p-6 text-sm text-muted-foreground">Opening this Soul…</p>;
  return <SoulConversation soulId={soulId} forceText={forceText} />;
}

export function SoulStudioRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setSoulId(resolveSoulId(id)));
    return () => window.cancelAnimationFrame(frame);
  }, [id]);
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-4 px-4 py-8">
      <h1 className="text-2xl font-semibold">Soul studio</h1>
      <p className="text-sm text-muted-foreground">A 2D picture workspace for this Soul. The full Studio app is still available.</p>
      <VisualRigPanel soulId={soulId} />
      <AcademyKonvaLayers />
      <Link href="/studio" className="text-sm text-primary underline">
        Open the full Studio
      </Link>
      <Link href={`/souls/${soulId}`} className="text-sm text-primary underline">
        Back to talk
      </Link>
    </main>
  );
}

export function SoulVideoRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setSoulId(resolveSoulId(id)));
    return () => window.cancelAnimationFrame(frame);
  }, [id]);
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">Soul video</h1>
      <VideoRoom soulName={soulId} />
    </main>
  );
}

export function SoulWorldRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setSoulId(resolveSoulId(id)));
    return () => window.cancelAnimationFrame(frame);
  }, [id]);
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">World</h1>
      <WorldCanvas soulName={soulId || "this Soul"} />
    </main>
  );
}

export function SoulGameRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setSoulId(resolveSoulId(id)));
    return () => window.cancelAnimationFrame(frame);
  }, [id]);
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">Play</h1>
      <PlayWorld title={soulId || "this Soul"} />
    </main>
  );
}
