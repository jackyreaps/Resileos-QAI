import { approvalNeeded, stateChange, stepDone } from "@/lib/overlay/bus";
import { toolsForPath } from "@/lib/tools/registry";
import { extraCommands } from "@/lib/commands/registry";
import { patchEmbodied } from "@/lib/soul/embodied";

export type SoulAct = {
  id: string;
  kind: "open" | "point" | "tool" | "narrate" | "walk";
  label: string;
  href?: string;
  target?: string;
};

const pending = new Map<string, SoulAct>();
const undoStack: Array<{ act: SoulAct; from: string }> = [];

export function proposeSoulAct(act: SoulAct): void {
  pending.set(act.id, act);
  approvalNeeded("soul", { act: act.id, label: act.label, href: act.href || "" });
  stateChange("soul", "approval", act.label.slice(0, 24));
  patchEmbodied({ mood: "thinking", caption: `May I ${act.label.toLowerCase()}?`, lookAt: act.href || act.target || "" });
}

export function pendingSoulAct(id: string): SoulAct | undefined {
  return pending.get(id);
}

export function approveSoulAct(id: string, routerPush: (href: string) => void): SoulAct | null {
  const act = pending.get(id);
  if (!act) return null;
  pending.delete(id);
  const from = typeof window === "undefined" ? "/" : window.location.pathname;
  undoStack.push({ act, from });
  if (act.kind === "walk" || act.kind === "open") {
    patchEmbodied({ walkingTo: act.href || "", lookAt: act.href || "", mood: "confident", caption: act.label });
    if (act.href) routerPush(act.href);
  }
  if (act.kind === "point" && act.target && typeof document !== "undefined") {
    const node = document.querySelector(act.target) as HTMLElement | null;
    node?.scrollIntoView({ block: "center", behavior: "smooth" });
    node?.classList.add("ring-2", "ring-primary");
    window.setTimeout(() => node?.classList.remove("ring-2", "ring-primary"), 2400);
    patchEmbodied({ lookAt: act.target, mood: "speaking", caption: act.label });
  }
  if (act.kind === "tool" && act.href) routerPush(act.href);
  if (act.kind === "narrate") patchEmbodied({ mood: "speaking", caption: act.label });
  stepDone("soul", { act: act.id, label: act.label });
  return act;
}

export function undoSoulAct(routerPush: (href: string) => void): SoulAct | null {
  const last = undoStack.pop();
  if (!last) return null;
  routerPush(last.from);
  patchEmbodied({ walkingTo: "", mood: "idle", caption: "Undid that step." });
  stateChange("soul", "undo", last.act.label.slice(0, 24));
  return last.act;
}

export function planActsFromSpeech(text: string, pathname: string): SoulAct[] {
  const lower = text.toLowerCase();
  const tools = toolsForPath(pathname);
  const commands = extraCommands();
  const acts: SoulAct[] = [];
  if (/open chat|go to chat/.test(lower)) acts.push({ id: "open-chat", kind: "open", label: "Open Chat", href: "/chat" });
  if (/open studio|go to studio/.test(lower)) acts.push({ id: "open-studio", kind: "open", label: "Open Studio", href: "/studio" });
  if (/open academy|learn this app/.test(lower)) acts.push({ id: "open-academy", kind: "open", label: "Open Academy", href: "/academy" });
  if (/open souls|talk/.test(lower) && /soul/.test(lower)) acts.push({ id: "open-souls", kind: "open", label: "Open Souls", href: "/souls" });
  const tool = tools.find((row) => lower.includes(row.name.toLowerCase()));
  if (tool) acts.push({ id: tool.id, kind: "tool", label: tool.name, href: tool.href });
  const command = commands.find((row) => lower.includes(row.name.toLowerCase()));
  if (command?.href) acts.push({ id: command.id, kind: "open", label: command.name, href: command.href });
  if (/point|show me|where is/.test(lower)) {
    acts.push({ id: "point-main", kind: "point", label: "Point at this room", target: "main" });
  }
  return acts;
}
