import { dbToGain, MUSIC_DB, SFX_DB, SFX_TABLE, type SfxEvent } from "@/lib/audio/sfx";
import { zoneForPath, type Zone } from "@/lib/audio/ambient";

let started = false;
let muted = true;
let music: { stop: () => void } | null = null;

async function tone() {
  return import("tone");
}

export function hubMuted(): boolean {
  return muted;
}

export async function setHubMuted(next: boolean): Promise<void> {
  muted = next;
  const Tone = await tone();
  Tone.getDestination().mute = next;
  if (!next) await Tone.start();
}

export async function playHubSfx(event: SfxEvent): Promise<void> {
  if (muted) return;
  const Tone = await tone();
  await Tone.start();
  const cue = SFX_TABLE[event];
  const synth = new Tone.Synth({ oscillator: { type: "sine" } }).toDestination();
  synth.volume.value = SFX_DB + cue.db;
  synth.triggerAttackRelease(cue.hz, cue.ms / 1000);
  window.setTimeout(() => synth.dispose(), cue.ms + 80);
}

export async function playHubZone(zone: Zone): Promise<void> {
  if (muted) return;
  const Tone = await tone();
  await Tone.start();
  started = true;
  music?.stop();
  const freqs: Record<Zone, number> = { hub: 196, academy: 247, studio: 220, commons: 174, play: 262 };
  const synth = new Tone.PolySynth(Tone.Synth).toDestination();
  synth.volume.value = MUSIC_DB;
  const root = freqs[zone];
  const loop = new Tone.Loop((time) => {
    synth.triggerAttackRelease([root, root * 1.5], "2n", time);
  }, "1n");
  loop.start(0);
  Tone.getTransport().start();
  music = {
    stop: () => {
      loop.stop();
      loop.dispose();
      synth.dispose();
    },
  };
}

export async function playHubPath(path: string): Promise<void> {
  await playHubZone(zoneForPath(path));
}

export function toneReady(): boolean {
  return started;
}

export function musicGain(): number {
  return dbToGain(MUSIC_DB);
}
