import { api, sessionUrl } from "@/lib/api";
import type { ChatReply } from "@/lib/types";
import type { SoulRecord } from "@/lib/souls";
import { abstainRaised, conflictRaised, stateChange } from "@/lib/overlay/bus";

function proseOf(data: ChatReply): string {
  return String(data.reply_text || data.value || data.answer || data.assist?.reply_text || "").trim();
}

export async function askSoul(soul: SoulRecord, message: string): Promise<{ text: string; status: string; live: boolean }> {
  try {
    const reply = await api<ChatReply>(sessionUrl("demo/ask"), {
      method: "POST",
      body: JSON.stringify({ message, demo: true }),
    });
    const status = String(reply.status || "OK").toUpperCase();
    if (status === "CONFLICT") conflictRaised(soul.soul_id);
    if (status === "ABSTAIN" || status === "UNKNOWN") abstainRaised(soul.soul_id);
    const text = proseOf(reply);
    if (text) {
      stateChange(soul.soul_id, "answered", "Soul answered");
      return { text, status, live: true };
    }
  } catch {
    /* preview fallback below */
  }

  const lower = message.toLowerCase();
  if (lower.includes("say that again")) {
    return { text: "Sure. I will say it more slowly.", status: "OK", live: false };
  }
  if (lower.includes("don't know") || lower.includes("do not know")) {
    abstainRaised(soul.soul_id);
    return { text: "I do not know that from the facts I have.", status: "ABSTAIN", live: false };
  }
  stateChange(soul.soul_id, "answered", "Local reply");
  return {
    text: `${soul.name} here. I heard: ${message}. Ask me about saved facts, or open Type if you would rather write.`,
    status: "DEMO",
    live: false,
  };
}
