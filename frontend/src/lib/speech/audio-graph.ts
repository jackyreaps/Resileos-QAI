let audioCtx: AudioContext | null = null;
let micAnalyser: AnalyserNode | null = null;
let ttsAnalyser: AnalyserNode | null = null;
let gainNode: GainNode | null = null;
let convolver: ConvolverNode | null = null;
let dryGain: GainNode | null = null;
let wetGain: GainNode | null = null;
let micSource: MediaStreamAudioSourceNode | null = null;

function impulse(ctx: AudioContext, seconds = 1.4, decay = 2.4): AudioBuffer {
  const length = Math.floor(ctx.sampleRate * seconds);
  const buffer = ctx.createBuffer(2, length, ctx.sampleRate);
  for (let channel = 0; channel < 2; channel += 1) {
    const data = buffer.getChannelData(channel);
    for (let i = 0; i < length; i += 1) {
      data[i] = (Math.random() * 2 - 1) * (1 - i / length) ** decay;
    }
  }
  return buffer;
}

export function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  if (!audioCtx) {
    const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctor) return null;
    audioCtx = new Ctor();
    micAnalyser = audioCtx.createAnalyser();
    ttsAnalyser = audioCtx.createAnalyser();
    gainNode = audioCtx.createGain();
    dryGain = audioCtx.createGain();
    wetGain = audioCtx.createGain();
    convolver = audioCtx.createConvolver();
    micAnalyser.fftSize = 256;
    ttsAnalyser.fftSize = 256;
    convolver.buffer = impulse(audioCtx);
    ttsAnalyser.connect(dryGain);
    ttsAnalyser.connect(convolver);
    convolver.connect(wetGain);
    dryGain.connect(gainNode);
    wetGain.connect(gainNode);
    gainNode.connect(audioCtx.destination);
    dryGain.gain.value = 1;
    wetGain.gain.value = 0;
  }
  return audioCtx;
}

export async function resumeAudio(): Promise<void> {
  const ctx = getAudioContext();
  if (ctx && ctx.state === "suspended") await ctx.resume();
}

export function connectMic(stream: MediaStream): void {
  const ctx = getAudioContext();
  if (!ctx || !micAnalyser) return;
  micSource?.disconnect();
  micSource = ctx.createMediaStreamSource(stream);
  micSource.connect(micAnalyser);
}

export function disconnectMic(): void {
  micSource?.disconnect();
  micSource = null;
}

export function connectTtsElement(audio: HTMLAudioElement): void {
  const ctx = getAudioContext();
  if (!ctx || !ttsAnalyser) return;
  try {
    const source = ctx.createMediaElementSource(audio);
    source.connect(ttsAnalyser);
  } catch {
    /* already connected */
  }
}

function levelOf(analyser: AnalyserNode | null): number {
  if (!analyser) return 0;
  const data = new Uint8Array(analyser.frequencyBinCount);
  analyser.getByteFrequencyData(data);
  if (!data.length) return 0;
  return data.reduce((sum, value) => sum + value, 0) / (data.length * 255);
}

export function getMicLevel(): number {
  return levelOf(micAnalyser);
}

export function getTTSLoudness(): number {
  return levelOf(ttsAnalyser);
}

export function applySpatialAudio(level: number): void {
  if (!gainNode || !wetGain || !dryGain) return;
  const distance = Math.max(0, 3 - level);
  const gain = Math.max(0.12, 1 - distance * 0.22);
  const wet = Math.min(0.85, distance * 0.28);
  gainNode.gain.value = gain;
  wetGain.gain.value = wet;
  dryGain.gain.value = 1 - wet * 0.45;
}

export function ttsInput(): AnalyserNode | null {
  getAudioContext();
  return ttsAnalyser;
}
