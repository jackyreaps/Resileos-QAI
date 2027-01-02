"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { approveSoulAct, pendingSoulAct, undoSoulAct } from "@/lib/soul/actions";
import { readActiveSoul, readEmbodied, subscribeEmbodied, type EmbodiedState } from "@/lib/soul/embodied";
import { subscribeOverlay } from "@/lib/overlay/bus";

export function EmbodiedSoulHost() {
  const router = useRouter();
  const pathname = usePathname();
  const [soul, setSoul] = useState<EmbodiedState>(readEmbodied());
  const [pendingId, setPendingId] = useState("");

  useEffect(() => subscribeEmbodied(setSoul), []);
  useEffect(() => {
    return subscribeOverlay((event) => {
      if (event.type === "approval_needed" && event.approval && typeof event.approval.act === "string") {
        setPendingId(event.approval.act);
      }
    });
  }, []);

  if (pathname?.startsWith("/docs")) return null;
  const soulId = soul.soulId || readActiveSoul();

  return (
    <div className="fixed bottom-20 left-3 z-40 flex flex-col gap-2" data-testid="embodied-soul-host">
      <Link href={`/souls/${soulId}`} className="flex items-center gap-2 rounded-full border border-border bg-card/90 px-2 py-1 shadow-md">
        <MedallionAvatar
          state={soul.mood === "confident" ? "speaking" : soul.mood === "unsure" ? "thinking" : soul.mood}
          micLevel={soul.loudness}
          size={36}
          label={`Talk to ${soul.name}`}
        />
        <span className="max-w-[10rem] truncate text-xs">{soul.caption}</span>
      </Link>
      {pendingId && pendingSoulAct(pendingId) ? (
        <div className="rounded-2xl border border-amber-300 bg-card p-2 text-xs shadow-lg" data-testid="soul-approve">
          <p>{pendingSoulAct(pendingId)?.label}</p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              className="rounded-full bg-primary px-2 py-1 text-primary-foreground"
              onClick={() => {
                approveSoulAct(pendingId, (href) => router.push(href));
                setPendingId("");
              }}
            >
              Approve
            </button>
            <button
              type="button"
              className="rounded-full border px-2 py-1"
              onClick={() => {
                undoSoulAct((href) => router.push(href));
                setPendingId("");
              }}
            >
              Undo
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
