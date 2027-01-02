"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { MedallionAvatar, type MedallionState } from "@/components/souls/MedallionAvatar";
import { TalkingPortrait } from "@/components/souls/TalkingPortrait";
import { AgentDepthPanel } from "@/components/souls/AgentDepthPanel";
import { loadHistory } from "@/lib/souls";
import { visemeFromSpeech, writeActiveSoul } from "@/lib/soul/embodied";
import { KOKORO_VOICES } from "@/lib/speech/voice-recipe";
import { requestMic } from "@/lib/speech/vad";
import { WaveformBar } from "@/components/souls/WaveformBar";
import { Button } from "@/components/ui/button";
import { PageSkeleton } from "@/components/ui/skeleton";
import { getMicLevel, getTTSLoudness } from "@/lib/speech/audio-graph";
import { chooseSttEngine, startListening, sttHonesty, type SttEngine, type SttSession } from "@/lib/speech/stt";
import { speakText, stopSpeaking, ttsHonesty, type TtsEngine } from "@/lib/speech/tts";
import { learnFromSignal, loadRecipe, saveRecipe, shortenForRecipe, type VoiceRecipe } from "@/lib/speech/voice-recipe";
import { askSoul } from "@/lib/soul-talk";
import { appendHistory, getSoul, type SoulRecord } from "@/lib/souls";
import { useSpatial } from "@/lib/spatial/store";
import { stateChange } from "@/lib/overlay/bus";

export function SoulConversation({ soulId, forceText = false }: { soulId: string; forceText?: boolean }) {
  const level = useSpatial((state) => state.level);
  const [soul, setSoul] = useState<SoulRecord | null>(null);
  const [live, setLive] = useState(false);
  const [recipe, setRecipe] = useState<VoiceRecipe | null>(null);
  const [mode, setMode] = useState<MedallionState>("idle");
  const [meter, setMeter] = useState(0);
  const [caption, setCaption] = useState("Tap to talk");
  const [lastReply, setLastReply] = useState("");
  const [typed, setTyped] = useState("");
  const [sttEngine, setSttEngine] = useState<SttEngine>("web_speech");
  const [ttsEngine, setTtsEngine] = useState<TtsEngine>("speechSynthesis");
  const [showType, setShowType] = useState(forceText);
  const [pip, setPip] = useState(false);
  const [micNote, setMicNote] = useState("");
  const session = useRef<SttSession | null>(null);
  const silence = useRef<number>(0);

  useEffect(() => {
    let cancelled = false;
    getSoul(soulId).then(({ soul: next, live: isLive }) => {
      if (cancelled) return;
      setSoul(next);
      setLive(isLive);
      const stored = loadRecipe(next.soul_id, {
        tts_voice: next.voice_anchor,
        tts_rate: next.voice_rate,
        voice_register: next.voice_register as VoiceRecipe["voice_register"],
      });
      setRecipe(stored);
      setShowType(forceText || !stored.prefers_voice);
      writeActiveSoul(next.soul_id, next.name);
    });
    chooseSttEngine().then(setSttEngine);
    return () => {
      cancelled = true;
      session.current?.stop();
      stopSpeaking();
    };
  }, [soulId, forceText]);

  useEffect(() => {
    let raf = 0;
    const tick = () => {
      setMeter(mode === "speaking" ? getTTSLoudness() : mode === "listening" ? getMicLevel() : 0);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [mode]);

  const finishTurn = useCallback(
    async (text: string, via: "voice" | "text") => {
      if (!soul || !recipe || !text.trim()) return;
      session.current?.stop();
      session.current = null;
      const userText = text.trim();
      appendHistory(soul.soul_id, { id: crypto.randomUUID(), role: "user", text: userText, at: Date.now(), mode: via });
      let nextRecipe = learnFromSignal(recipe, via === "voice" ? "spoke" : "typed");
      if (/say that again/i.test(userText)) nextRecipe = learnFromSignal(nextRecipe, "say_again");
      if (/too formal/i.test(userText)) nextRecipe = learnFromSignal(nextRecipe, "too_formal");
      setMode("thinking");
      setCaption("Thinking…");
      const reply = await askSoul(soul, userText);
      const spoken = shortenForRecipe(reply.text, nextRecipe);
      appendHistory(soul.soul_id, { id: crypto.randomUUID(), role: "soul", text: spoken, at: Date.now(), mode: via });
      setCaption(spoken);
      setLastReply(spoken);
      setMode("speaking");
      const engine = nextRecipe.captions_only ? "speechSynthesis" : await speakText(spoken, nextRecipe, level);
      setTtsEngine(engine);
      saveRecipe(nextRecipe);
      setRecipe(nextRecipe);
      setMode("idle");
      setCaption("Tap to talk");
      window.clearTimeout(silence.current);
      silence.current = window.setTimeout(() => {
        const quieter = learnFromSignal(nextRecipe, "silence");
        saveRecipe(quieter);
        setRecipe(quieter);
      }, 12000);
    },
    [soul, recipe, level],
  );

  async function startTalk() {
    if (!soul || !recipe) return;
    window.clearTimeout(silence.current);
    if (mode === "speaking") {
      stopSpeaking();
      const slower = learnFromSignal(recipe, "interrupt");
      saveRecipe(slower);
      setRecipe(slower);
      stateChange(soul.soul_id, "interrupt", "Stopped talking");
    }
    if (sttEngine === "typed") {
      setShowType(true);
      setCaption("Type instead");
      return;
    }
    setMode("listening");
    setCaption("Listening…");
    session.current = await startListening((transcript, final) => {
      setCaption(transcript);
      if (mode === "speaking") stopSpeaking();
      if (final && transcript.trim().split(/\s+/).length > 1) {
        void finishTurn(transcript, "voice");
      }
    }, recipe.language);
    setSttEngine(session.current.engine);
  }

  if (!soul || !recipe) return <PageSkeleton label="Opening this Soul…" />;

  return (
    <div className="relative flex min-h-[calc(100vh-7rem)] flex-col items-center justify-center gap-6 px-4 py-8">
      <TalkingPortrait
        name={soul.name}
        role={soul.role_title || "Soul"}
        mood={mode}
        viseme={visemeFromSpeech(caption, meter)}
        loudness={meter}
        caption={caption}
        transcript={loadHistory(soul.soul_id).map((row) => ({ role: row.role, text: row.text }))}
        pip={pip}
        onTogglePip={() => setPip((value) => !value)}
        onTalk={() => {
          if (mode === "listening") {
            session.current?.stop();
            setMode("idle");
            setCaption("Tap to talk");
            return;
          }
          void startTalk();
        }}
      />
      <AgentDepthPanel soulId={soul.soul_id} />
      <div className="flex flex-wrap justify-center gap-2 text-xs">
        <label>
          Voice
          <select
            className="ml-2 rounded-full border border-border bg-card px-2 py-1"
            value={recipe.tts_voice}
            onChange={(event) => {
              const next = { ...recipe, tts_voice: event.target.value };
              saveRecipe(next);
              setRecipe(next);
            }}
          >
            {KOKORO_VOICES.map((voice) => (
              <option key={voice} value={voice}>
                {voice}
              </option>
            ))}
          </select>
        </label>
        <label>
          Speed
          <input
            className="ml-2 w-24"
            type="range"
            min={0.8}
            max={1.4}
            step={0.05}
            value={recipe.tts_rate}
            onChange={(event) => {
              const next = { ...recipe, tts_rate: Number(event.target.value) };
              saveRecipe(next);
              setRecipe(next);
            }}
          />
        </label>
        <label>
          Language
          <select
            className="ml-2 rounded-full border border-border bg-card px-2 py-1"
            value={recipe.language}
            onChange={(event) => {
              const next = { ...recipe, language: event.target.value };
              saveRecipe(next);
              setRecipe(next);
            }}
          >
            <option value="en-US">English</option>
            <option value="es-ES">Spanish</option>
            <option value="fr-FR">French</option>
          </select>
        </label>
        <button
          type="button"
          className="rounded-full border px-2 py-1"
          onClick={() => {
            const next = { ...recipe, captions_only: !recipe.captions_only };
            saveRecipe(next);
            setRecipe(next);
          }}
        >
          {recipe.captions_only ? "Captions only" : "Speak replies"}
        </button>
        <button
          type="button"
          className="rounded-full border px-2 py-1"
          onClick={() => {
            void requestMic().then((result) => setMicNote(result.reason));
          }}
        >
          Check microphone
        </button>
        {micNote ? <span>{micNote}</span> : null}
        <Link href={`/souls/${soul.soul_id}/profile`} className="underline">
          Public profile
        </Link>
        <Link href={`/souls/${soul.soul_id}/hire`} className="underline">
          Hire
        </Link>
      </div>
      <p className="text-sm text-muted-foreground">{soul.role_title || "Soul"}</p>
      <h1 className="text-2xl font-semibold">{soul.name}</h1>
      <MedallionAvatar
        state={mode}
        micLevel={meter}
        size={128}
        label={mode === "speaking" ? "Tap to interrupt" : "Tap to talk"}
        onTap={() => {
          if (mode === "listening") {
            session.current?.stop();
            setMode("idle");
            setCaption("Tap to talk");
            return;
          }
          void startTalk();
        }}
      />
      <WaveformBar active={mode === "listening" || mode === "speaking"} level={meter} />
      <p className="max-w-md text-center text-sm text-muted-foreground" aria-live="polite">
        {caption}
      </p>
      {lastReply ? (
        <p className="max-w-lg rounded-2xl border border-border bg-card/90 px-4 py-3 text-center text-sm">{lastReply}</p>
      ) : null}
      <p className="max-w-md text-center text-xs text-muted-foreground">
        {live ? "This Soul is loaded from the live list." : "Showing a local stand-in because the Soul list is offline."}{" "}
        Voice engine: {sttEngine === "whisper_stream" ? "on-device Whisper" : sttEngine === "web_speech" ? "browser speech" : "typing"}. {sttHonesty(sttEngine)} {ttsHonesty(ttsEngine)}
      </p>
      <div className="flex flex-wrap justify-center gap-2">
        <Button type="button" variant="outline" size="sm" onClick={() => setShowType((value) => !value)}>
          {showType ? "Hide typing" : "Type instead"}
        </Button>
        <Button asChild variant="ghost" size="sm">
          <Link href={`/souls/${soul.soul_id}/history`}>History</Link>
        </Button>
        <Button asChild variant="ghost" size="sm">
          <Link href={`/souls/${soul.soul_id}/chronicle`}>Chronicle</Link>
        </Button>
        <Button asChild variant="ghost" size="sm">
          <Link href={`/souls/${soul.soul_id}/studio`}>Studio</Link>
        </Button>
        <Button asChild variant="ghost" size="sm">
          <Link href={`/souls/${soul.soul_id}/game`}>Play</Link>
        </Button>
      </div>
      {showType ? (
        <form
          className="flex w-full max-w-md gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const value = typed;
            setTyped("");
            void finishTurn(value, "text");
          }}
        >
          <label className="sr-only" htmlFor="soul-type">
            Type to this Soul
          </label>
          <input
            id="soul-type"
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
            className="h-11 flex-1 rounded-full border border-border bg-card px-4 text-sm"
            placeholder="Type a message"
          />
          <Button type="submit">Send</Button>
        </form>
      ) : null}
    </div>
  );
}
