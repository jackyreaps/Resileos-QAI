import { KOKORO_VOLUME } from "@/lib/overlay/manager";
import { applySpatialAudio, connectTtsElement, getAudioContext, resumeAudio } from "./audio-graph";
import { devicePrefersLightSpeech } from "./stt";
import type { VoiceRecipe } from "./voice-recipe";

type KokoroLike = {
  generate: (text: string, opts: { voice: string; speed?: number }) => Promise<{ toBlob?: () => Blob; audio?: Float32Array; sampling_rate?: number }>;
};

let kokoro: KokoroLike | null = null;
let kokoroTried = false;
let currentAudio: HTMLAudioElement | null = null;
let speaking = false;

export type TtsEngine = "kokoro" | "speechSynthesis";

export function currentSpeech(): { speaking: boolean } {
  return { speaking };
}

export async function loadKokoro(): Promise<boolean> {
  if (kokoro) return true;
  if (kokoroTried || devicePrefersLightSpeech()) return false;
  kokoroTried = true;
  try {
    const mod = await import("kokoro-js");
    const tts = await mod.KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX", {
      dtype: "q8",
      device: "wasm",
    });
    kokoro = tts as unknown as KokoroLike;
    return true;
  } catch {
    kokoro = null;
    return false;
  }
}

export function stopSpeaking(): void {
  speaking = false;
  if (typeof window !== "undefined" && window.speechSynthesis) window.speechSynthesis.cancel();
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.src = "";
    currentAudio = null;
  }
}

function speakNative(text: string, recipe: VoiceRecipe, volume: number): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !window.speechSynthesis) {
      resolve();
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = recipe.language || "en-US";
    utterance.rate = recipe.tts_rate;
    utterance.volume = volume;
    utterance.pitch = recipe.voice_register === "low" ? 0.85 : recipe.voice_register === "playful" ? 1.15 : 1;
    const voices = window.speechSynthesis.getVoices();
    const preferFemale = recipe.tts_voice.startsWith("af_") || recipe.tts_voice.startsWith("bf_");
    const match = voices.find((voice) => (preferFemale ? /female|woman|samantha|zira/i : /male|man|david|daniel/i).test(voice.name));
    if (match) utterance.voice = match;
    utterance.onend = () => {
      speaking = false;
      resolve();
    };
    utterance.onerror = () => {
      speaking = false;
      resolve();
    };
    speaking = true;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  });
}

async function blobFromKokoro(text: string, recipe: VoiceRecipe): Promise<Blob | null> {
  if (!kokoro) return null;
  const audio = await kokoro.generate(text, { voice: recipe.tts_voice, speed: recipe.tts_rate });
  if (audio.toBlob) return audio.toBlob();
  if (audio.audio && audio.sampling_rate) {
    const ctx = getAudioContext();
    if (!ctx) return null;
    const buffer = ctx.createBuffer(1, audio.audio.length, audio.sampling_rate);
    buffer.getChannelData(0).set(audio.audio);
    return bufferToWave(buffer);
  }
  return null;
}

function bufferToWave(buffer: AudioBuffer): Blob {
  const samples = buffer.getChannelData(0);
  const bytes = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(bytes);
  const write = (offset: number, text: string) => {
    for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i));
  };
  write(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  write(8, "WAVE");
  write(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, buffer.sampleRate, true);
  view.setUint32(28, buffer.sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  write(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i += 1, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([bytes], { type: "audio/wav" });
}

export async function speakText(text: string, recipe: VoiceRecipe, level = 3): Promise<TtsEngine> {
  const clean = text.trim();
  if (!clean) return "speechSynthesis";
  stopSpeaking();
  await resumeAudio();
  applySpatialAudio(level);
  const ready = await loadKokoro();
  if (ready) {
    try {
      const blob = await blobFromKokoro(clean, recipe);
      if (blob) {
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audio.crossOrigin = "anonymous";
        currentAudio = audio;
        connectTtsElement(audio);
        speaking = true;
        await audio.play();
        await new Promise<void>((resolve) => {
          audio.onended = () => resolve();
          audio.onerror = () => resolve();
        });
        URL.revokeObjectURL(url);
        speaking = false;
        return "kokoro";
      }
    } catch {
      /* fall back */
    }
  }
  await speakNative(clean, recipe, 1);
  return "speechSynthesis";
}

export async function speakHint(text: string): Promise<void> {
  const recipe: VoiceRecipe = {
    recipe_id: "hint",
    soul_id: "hint",
    stt_engine: "typed",
    tts_voice: "af_bella",
    tts_rate: 1,
    voice_register: "neutral",
    prefers_voice: true,
    avg_response_len: 8,
    keep_score: 1,
    checkpoint_hash: "",
    language: "en-US",
    captions_only: false,
  };
  await speakNative(text, recipe, KOKORO_VOLUME);
}

export function ttsHonesty(engine: TtsEngine): string {
  if (engine === "kokoro") return "Speaking with the on-device Kokoro voice.";
  return "Speaking with the browser voice. Kokoro loads only when this device can spare the memory.";
}
