export type Zone = "hub" | "academy" | "studio" | "commons" | "play";

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let current: OscillatorNode | null = null;
let muted = true;

function ensure(): AudioContext | null {
  if (typeof window === "undefined") return null;
  if (!ctx) {
    const Ctor = window.AudioContext || (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctor) return null;
    ctx = new Ctor();
    master = ctx.createGain();
    master.gain.value = 0;
    master.connect(ctx.destination);
  }
  return ctx;
}

const ZONE_FREQ: Record<Zone, number> = {
  hub: 196,
  academy: 247,
  studio: 220,
  commons: 174,
  play: 262,
};

export function ambientMuted(): boolean {
  return muted;
}

export function setAmbientMuted(next: boolean): void {
  muted = next;
  const audio = ensure();
  if (!audio || !master) return;
  if (!muted) void audio.resume();
  master.gain.setTargetAtTime(muted ? 0 : 0.035, audio.currentTime, 0.08);
  void import("@/lib/audio/tone-hub").then(({ setHubMuted, playHubZone }) => {
    void setHubMuted(next);
    if (!next) void playHubZone("hub");
  });
}

export function playZone(zone: Zone): void {
  const audio = ensure();
  if (!audio || !master) return;
  current?.stop();
  const osc = audio.createOscillator();
  const filter = audio.createBiquadFilter();
  osc.type = "sine";
  osc.frequency.value = ZONE_FREQ[zone];
  filter.type = "lowpass";
  filter.frequency.value = 640;
  osc.connect(filter);
  filter.connect(master);
  osc.start();
  current = osc;
  if (!muted) {
    void import("@/lib/audio/tone-hub").then(({ playHubZone, playHubSfx }) => {
      void playHubZone(zone);
      void playHubSfx("whoosh");
    });
  }
}

export function zoneForPath(path: string): Zone {
  if (path.startsWith("/academy")) return "academy";
  if (path.startsWith("/studio") || path.startsWith("/video")) return "studio";
  if (path.startsWith("/commons") || path.startsWith("/hubs")) return "commons";
  if (path.startsWith("/game")) return "play";
  return "hub";
}
