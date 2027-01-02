import { getMicLevel } from "@/lib/speech/audio-graph";

export type VadHandle = { stop: () => void };

export function startVoiceActivity(onSpeech: (active: boolean) => void, threshold = 0.08): VadHandle {
  let active = false;
  let raf = 0;
  const tick = () => {
    const level = getMicLevel();
    const next = level >= threshold;
    if (next !== active) {
      active = next;
      onSpeech(active);
    }
    raf = window.requestAnimationFrame(tick);
  };
  raf = window.requestAnimationFrame(tick);
  return {
    stop: () => window.cancelAnimationFrame(raf),
  };
}

export async function requestMic(): Promise<{ ok: boolean; reason: string }> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    return { ok: false, reason: "This browser cannot open a microphone. Type instead." };
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((track) => track.stop());
    return { ok: true, reason: "Microphone is ready." };
  } catch {
    return { ok: false, reason: "Microphone permission was denied. You can still type." };
  }
}
