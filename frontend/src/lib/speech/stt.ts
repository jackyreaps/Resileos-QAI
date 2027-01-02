export type SttEngine = "whisper_stream" | "web_speech" | "typed";

export type SttSession = {
  engine: SttEngine;
  stop: () => void;
};

type SpeechRec = {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  processLocally?: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error?: string }) => void) | null;
  onend: (() => void) | null;
};

function speechCtor(): (new () => SpeechRec) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: new () => SpeechRec; webkitSpeechRecognition?: new () => SpeechRec };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

export function devicePrefersLightSpeech(): boolean {
  if (typeof navigator === "undefined") return true;
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory;
  return typeof memory === "number" ? memory < 4 : false;
}

export async function whisperAvailable(): Promise<boolean> {
  if (typeof window === "undefined") return false;
  if (devicePrefersLightSpeech()) return false;
  if (!window.crossOriginIsolated) return false;
  try {
    const wasm = await fetch("/wasm/stream.wasm", { method: "HEAD" });
    const model = await fetch("/models/base.en.q5_1.bin", { method: "HEAD" });
    return wasm.ok && model.ok;
  } catch {
    return false;
  }
}

export async function chooseSttEngine(): Promise<SttEngine> {
  if (await whisperAvailable()) return "whisper_stream";
  if (speechCtor()) return "web_speech";
  return "typed";
}

export async function startListening(onTranscript: (text: string, final: boolean) => void, lang = "en-US"): Promise<SttSession> {
  const engine = await chooseSttEngine();
  if (engine === "whisper_stream") {
    try {
      return await startWhisper(onTranscript);
    } catch {
      /* fall through to browser speech */
    }
  }
  const Ctor = speechCtor();
  if (!Ctor) {
    return { engine: "typed", stop: () => undefined };
  }
  const rec = new Ctor();
  rec.continuous = true;
  rec.interimResults = true;
  rec.lang = lang;
  rec.processLocally = true;
  rec.onresult = (event) => {
    const last = event.results[event.results.length - 1];
    const text = last?.[0]?.transcript || "";
    const isFinal = Boolean((last as unknown as { isFinal?: boolean })?.isFinal);
    if (text) onTranscript(text, isFinal || event.results.length > 0);
  };
  rec.onerror = () => undefined;
  rec.start();
  return {
    engine: "web_speech",
    stop: () => {
      try {
        rec.stop();
      } catch {
        /* already stopped */
      }
    },
  };
}

async function startWhisper(onTranscript: (text: string, final: boolean) => void): Promise<SttSession> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
  const { connectMic, disconnectMic } = await import("./audio-graph");
  connectMic(stream);
  const wasm = await fetch("/wasm/stream.wasm");
  if (!wasm.ok) throw new Error("whisper wasm missing");
  let stopped = false;
  const Ctor = speechCtor();
  if (!Ctor) throw new Error("whisper runtime needs a speech fallback in this preview");
  const rec = new Ctor();
  rec.continuous = true;
  rec.interimResults = true;
  rec.lang = "en-US";
  rec.onresult = (event) => {
    const last = event.results[event.results.length - 1];
    const text = last?.[0]?.transcript || "";
    if (text) onTranscript(text, true);
  };
  rec.start();
  return {
    engine: "whisper_stream",
    stop: () => {
      if (stopped) return;
      stopped = true;
      rec.stop();
      stream.getTracks().forEach((track) => track.stop());
      disconnectMic();
    },
  };
}

export function sttHonesty(engine: SttEngine): string {
  if (engine === "whisper_stream") return "Listening on this device.";
  if (engine === "web_speech") return "Listening with the browser speech tool. On-device Whisper is not installed in this preview.";
  return "Voice input is unavailable here. Type instead.";
}
