"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

const SHOTS = ["Open on the Soul", "Show the saved fact", "Hold on the proof", "Close on the next step"];

export function VideoRoom({ soulName }: { soulName?: string }) {
  const [index, setIndex] = useState(0);
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        {soulName ? `${soulName} can plan a short clip here.` : "Plan a short clip here."} Full video generation tools are not running in this preview. You can still step through a storyboard.
      </p>
      <div className="flex h-48 items-center justify-center rounded-3xl border border-border bg-card text-center">
        <div>
          <div className="text-xs uppercase tracking-wide text-muted-foreground">Shot {index + 1}</div>
          <div className="mt-2 text-lg font-medium">{SHOTS[index]}</div>
        </div>
      </div>
      <div className="flex gap-2">
        <Button type="button" variant="outline" onClick={() => setIndex((value) => Math.max(0, value - 1))}>
          Previous shot
        </Button>
        <Button type="button" onClick={() => setIndex((value) => Math.min(SHOTS.length - 1, value + 1))}>
          Next shot
        </Button>
      </div>
    </div>
  );
}
