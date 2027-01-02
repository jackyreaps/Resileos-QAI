import { api, sessionUrl } from "@/lib/api";
import type { ChatReply } from "@/lib/types";

function prose(data: ChatReply): string {
  return String(data.reply_text || data.value || data.answer || data.assist?.reply_text || "").trim();
}

export async function askSample(message: string): Promise<string> {
  const reply = await api<ChatReply>(sessionUrl("demo/ask"), {
    method: "POST",
    body: JSON.stringify({ message, demo: true }),
  });
  return prose(reply);
}

export async function summarizeLines(title: string, lines: string[]): Promise<string> {
  const body = lines.filter(Boolean).slice(0, 6).join("; ");
  if (!body) return `${title} has no live notes yet.`;
  try {
    const text = await askSample(`Summarize in one short sentence for a person using ${title}: ${body}`);
    if (text) return text;
  } catch {
    /* fall through to a local summary */
  }
  return `${title}: ${lines[0] || "live state is ready"}.`;
}

export function localSuggestions(pathname: string): string[] {
  if (pathname.startsWith("/chat")) return ["Ask a sample question", "Check a public page", "Review overnight notes"];
  if (pathname.startsWith("/studio/cinema")) return ["Build the cinema beat", "Check the mix", "Open the preview"];
  if (pathname.startsWith("/studio")) return ["Swap the picture style", "Share a costume pack", "Open cinema"];
  if (pathname.startsWith("/compute")) return ["See which nodes are paused", "Check pending settlement"];
  if (pathname.startsWith("/guard")) return ["Read the latest gate", "See the 15-minute window"];
  if (pathname.startsWith("/tuner")) return ["Review waiting suggestions", "Approve only after a person checks"];
  if (pathname.startsWith("/souls")) return ["Talk to this Soul", "Open the chronicle", "Try a costume"];
  if (pathname.startsWith("/characters")) return ["See remaining steps", "Form a party", "Run a safe read"];
  if (pathname.startsWith("/hubs")) return ["Set sharing for this hub", "Fork a starter memory"];
  if (pathname.startsWith("/academy")) return ["Continue the current trial", "Open guild tracks"];
  return ["Open the living map", "Talk to a Soul", "See everything Resileos can do"];
}
