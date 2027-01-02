"use client";

import { MedallionAvatar, type MedallionState } from "@/components/souls/MedallionAvatar";
import { mouthOpen, type Viseme } from "@/lib/soul/embodied";

export function TalkingPortrait({
  name,
  role,
  mood,
  viseme,
  loudness,
  caption,
  transcript,
  pip,
  onTogglePip,
  onTalk,
}: {
  name: string;
  role: string;
  mood: MedallionState | "confident" | "unsure";
  viseme: Viseme;
  loudness: number;
  caption: string;
  transcript: Array<{ role: string; text: string }>;
  pip: boolean;
  onTogglePip: () => void;
  onTalk: () => void;
}) {
  const open = mouthOpen(viseme, loudness);
  const avatarState: MedallionState = mood === "confident" ? "speaking" : mood === "unsure" ? "thinking" : mood;
  return (
    <section className="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(16rem,0.8fr)]" data-testid="talking-portrait">
      <div className="relative overflow-hidden rounded-[2rem] border border-border bg-slate-950 p-6 text-white">
        <p className="text-xs uppercase tracking-[0.2em] text-cyan-200">Talking view</p>
        <div className="mt-6 flex flex-col items-center gap-4">
          <div className="relative">
            <MedallionAvatar state={avatarState} micLevel={loudness} size={168} label={`Talk to ${name}`} onTap={onTalk} />
            <span
              className="absolute left-1/2 top-[62%] h-3 w-10 -translate-x-1/2 rounded-full bg-cyan-200/80"
              style={{ transform: `translateX(-50%) scaleY(${0.4 + open * 2})` }}
              aria-hidden
            />
          </div>
          <div className="text-center">
            <h1 className="text-2xl font-semibold">{name}</h1>
            <p className="text-sm text-slate-300">{role}</p>
          </div>
          <p className="max-w-lg text-center text-sm" aria-live="polite" data-testid="soul-caption">
            {caption}
          </p>
        </div>
        {pip ? (
          <div className="absolute bottom-4 right-4 h-24 w-32 rounded-xl border border-white/20 bg-slate-800 text-[10px] text-slate-300" data-testid="user-pip">
            Your camera
          </div>
        ) : null}
        <button type="button" className="absolute bottom-4 left-4 rounded-full bg-white/10 px-3 py-1 text-xs" onClick={onTogglePip}>
          {pip ? "Hide my camera" : "Show my camera"}
        </button>
      </div>
      <aside className="rounded-[2rem] border border-border bg-card p-4" data-testid="soul-transcript">
        <h2 className="text-sm font-medium">Transcript</h2>
        <ol className="mt-3 max-h-[28rem] space-y-2 overflow-auto text-sm">
          {transcript.length ? (
            transcript.map((row, index) => (
              <li key={`${row.role}-${index}`} className="rounded-xl bg-muted px-3 py-2">
                <span className="text-xs text-muted-foreground">{row.role === "user" ? "You" : name}</span>
                <p>{row.text}</p>
              </li>
            ))
          ) : (
            <li className="text-muted-foreground">No turns yet. Talk or type to start.</li>
          )}
        </ol>
      </aside>
    </section>
  );
}
