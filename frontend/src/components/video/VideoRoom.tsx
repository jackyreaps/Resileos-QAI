"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { PulseLottie } from "@/components/visual/PulseLottie";
import { MathExplainer } from "@/components/visual/MathExplainer";

const SHOTS = ["Open on the Soul", "Show the saved fact", "Hold on the proof", "Close on the next step"];

export function VideoRoom({ soulName }: { soulName?: string }) {
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  async function exportGif() {
    setBusy(true);
    setDone(false);
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 320;
      canvas.height = 180;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      const frames: ImageData[] = [];
      for (let i = 0; i < SHOTS.length; i += 1) {
        ctx.fillStyle = "#0f172a";
        ctx.fillRect(0, 0, 320, 180);
        ctx.fillStyle = "#e2e8f0";
        ctx.font = "16px sans-serif";
        ctx.fillText(SHOTS[i], 24, 96);
        frames.push(ctx.getImageData(0, 0, 320, 180));
      }
      const gifenc = await import("gifenc");
      const gif = gifenc.GIFEncoder();
      for (const frame of frames) {
        const palette = gifenc.quantize(frame.data, 256);
        const indexMap = gifenc.applyPalette(frame.data, palette);
        gif.writeFrame(indexMap, 320, 180, { palette, delay: 600 });
      }
      gif.finish();
      const bytes = gif.bytes();
      const copy = new Uint8Array(bytes.byteLength);
      copy.set(bytes);
      const blob = new Blob([copy], { type: "image/gif" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "storyboard.gif";
      link.click();
      URL.revokeObjectURL(url);
      setDone(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        {soulName ? `${soulName} can plan a short clip here.` : "Plan a short clip here."} Full video generation tools are not running in this preview. You can still step through a storyboard.
        Cinema composition specs from the native media packet can plug into this same timeline.
      </p>
      <div className="flex h-48 items-center justify-center rounded-3xl border border-border bg-card text-center">
        <div>
          <div className="text-xs uppercase tracking-wide text-muted-foreground">Shot {index + 1}</div>
          <div className="mt-2 text-lg font-medium">{SHOTS[index]}</div>
        </div>
      </div>
      <ol className="flex gap-2 overflow-x-auto text-xs">
        {SHOTS.map((shot, shotIndex) => (
          <li key={shot}>
            <button
              type="button"
              className={`rounded-full px-3 py-1 ${shotIndex === index ? "bg-primary text-primary-foreground" : "bg-muted"}`}
              onClick={() => setIndex(shotIndex)}
            >
              {shotIndex + 1}
            </button>
          </li>
        ))}
      </ol>
      <MathExplainer label="Native preview frames for this clip." />
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" onClick={() => setIndex((value) => Math.max(0, value - 1))}>
          Previous shot
        </Button>
        <Button type="button" onClick={() => setIndex((value) => Math.min(SHOTS.length - 1, value + 1))}>
          Next shot
        </Button>
        <Button type="button" variant="secondary" onClick={() => void exportGif()}>
          {busy ? "Encoding…" : "Export GIF"}
        </Button>
        {busy ? <PulseLottie label="Encoding GIF" /> : null}
        {done ? <PulseLottie label="GIF ready" /> : null}
      </div>
    </div>
  );
}
