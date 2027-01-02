"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";
import { AgentEye } from "@/components/characters/AgentEye";
import { AgentStrip } from "@/components/characters/AgentStrip";
import { HomePulse } from "@/components/home-pulse";
import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { PlayWorld } from "@/components/game/PlayWorld";
import { WorldCanvas } from "@/components/world/WorldCanvas";
import { summarizeLines } from "@/lib/ai";
import { sessionUrl } from "@/lib/api";
import { readAcademySession, type TrialsPayload } from "@/lib/chiron";
import { hubApi } from "@/lib/hub-cache";
import { fetchComputeStatus, fetchGuardStatus, fetchTunerStatus } from "@/lib/reliability";
import { friendlyApiMessage } from "@/lib/trial";
import type { GuildTracksPayload } from "@/lib/guilds";
import type { HubUpdatesPayload, TemplateRow, Triple } from "@/lib/types";

export type LiveKind =
  | "chat"
  | "studio"
  | "academy"
  | "crawler"
  | "characters"
  | "souls"
  | "hubs"
  | "guilds"
  | "proof"
  | "game"
  | "world"
  | "video"
  | "files"
  | "research"
  | "social"
  | "improve"
  | "cinema"
  | "docs"
  | "compute"
  | "guard"
  | "tuner";

type AgentRow = { soul_id: string; name: string; role_title?: string };
type CommonsPost = { post_id?: string; caption?: string; moniker?: string };

export function LiveAppWindow({
  kind,
  title,
  detail,
  expanded,
  href,
  embed = true,
}: {
  kind: LiveKind;
  title: string;
  detail: "far" | "mid" | "near";
  expanded?: boolean;
  href?: string;
  embed?: boolean;
}) {
  const root = useRef<HTMLElement | null>(null);
  const [visible, setVisible] = useState(false);
  const [lines, setLines] = useState<string[]>(["Reading live state…"]);
  const [agents, setAgents] = useState<AgentRow[]>([]);
  const [trials, setTrials] = useState<TrialsPayload | null>(null);
  const [guilds, setGuilds] = useState<GuildTracksPayload | null>(null);
  const [error, setError] = useState("");
  const [summary, setSummary] = useState("");
  const [tick, setTick] = useState(0);
  const shouldFetch = visible && (detail !== "far" || Boolean(expanded));

  useEffect(() => {
    const node = root.current;
    if (!node) return;
    const canvas = node.closest("[data-testid='spatial-canvas']");
    const observer = new IntersectionObserver(
      ([entry]) => setVisible(Boolean(entry?.isIntersecting)),
      { root: canvas instanceof Element ? canvas : null, threshold: 0.08 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!shouldFetch) return;
    let cancelled = false;
    async function load() {
      setError("");
      let nextLines: string[] = [];
      try {
        if (kind === "chat" || kind === "world") {
          const [demo, updates] = await Promise.all([
            hubApi<{ facts?: number; triples?: Triple[] }>(sessionUrl("demo")),
            hubApi<HubUpdatesPayload>("/api/hub/updates?hub_id=anon").catch(() => null),
          ]);
          let conversations: { conversations?: Array<{ title?: string; id?: string }> } | null = null;
          try {
            const me = await hubApi<{ email?: string; username?: string; signed_in?: boolean }>("/api/session/me");
            const username = me?.username || me?.email;
            if (username) {
              conversations = await hubApi<{ conversations?: Array<{ title?: string; id?: string }> }>(
                sessionUrl(`conversations?username=${encodeURIComponent(username)}&hub_id=anon`),
              );
            }
          } catch {
            conversations = null;
          }
          if (cancelled) return;
          const facts = (demo.triples || []).slice(0, detail === "near" || expanded ? 4 : 2).map((row) => `${row.subject} ${row.relation} ${row.obj}`);
          const notes = (updates?.evolutions || []).slice(0, 2).map((item) => item.title);
          const recent = (conversations?.conversations || []).slice(0, 2).map((row) => row.title || row.id || "Saved chat");
          nextLines = [
            `${demo.facts ?? facts.length} saved facts`,
            "If a fact is missing, Chat searches the web and shows the pages.",
            ...facts,
            ...(notes.length ? notes : ["No new learning notes"]),
            ...recent,
          ];
        } else if (kind === "hubs") {
          const list = await hubApi<{ templates?: TemplateRow[] }>(sessionUrl("demo/templates"));
          nextLines = (list.templates || []).map((row) => row.title);
        } else if (kind === "academy" || kind === "crawler") {
          const session = readAcademySession();
          const souls = await hubApi<{ souls?: Array<{ soul_id: string }> }>("/api/souls");
          const soulId = session.soulId || souls.souls?.[0]?.soul_id || "";
          if (!soulId) {
            nextLines = ["No Soul yet. Open Academy to start."];
          } else {
            const payload = await hubApi<TrialsPayload>(`/api/chiron/${encodeURIComponent(soulId)}/trials`);
            if (cancelled) return;
            setTrials(payload);
            const active = payload.active || payload.trials.find((row) => row.progress.status === "IN_PROGRESS");
            nextLines = payload.trials
              .map((row) => `${row.trial.title}: ${row.progress.status.toLowerCase()}`)
              .concat(active ? [`Now: ${active.trial.subtitle}`] : []);
          }
        } else if (kind === "characters" || kind === "research" || kind === "souls") {
          const payload = await hubApi<{ agents?: AgentRow[]; souls?: AgentRow[] }>(kind === "souls" ? "/api/souls" : "/api/agents");
          if (cancelled) return;
          const rows = payload.agents || payload.souls || [];
          setAgents(rows);
          nextLines = rows.map((row) => `${row.name}${row.role_title ? ` · ${row.role_title}` : ""}`);
        } else if (kind === "guilds") {
          const souls = await hubApi<{ souls?: Array<{ soul_id: string }> }>("/api/souls");
          const soulId = souls.souls?.[0]?.soul_id || "";
          if (!soulId) {
            nextLines = ["Guild tracks need a Soul."];
          } else {
            const payload = await hubApi<GuildTracksPayload>(`/api/guilds/${encodeURIComponent(soulId)}/tracks`);
            if (cancelled) return;
            setGuilds(payload);
            nextLines = payload.tracks.map((row) => `${row.track.title}: ${row.progress.status.toLowerCase()} · ${row.community_count} shared`);
          }
        } else if (kind === "proof") {
          nextLines = ["Paste a receipt on the Proof page to check it.", "Latest check stays on that page."];
        } else if (kind === "files") {
          const data = await hubApi<{ files?: Array<{ name: string }> }>(sessionUrl("files"));
          nextLines = (data.files || []).map((file) => file.name);
          if (!nextLines.length) nextLines = ["No files yet. Sign in to keep uploads."];
        } else if (kind === "video") {
          nextLines = ["Storyboard preview is ready.", "Full clip generation is coming soon."];
        } else if (kind === "social") {
          const feed = await hubApi<{ posts?: CommonsPost[] }>("/api/social/feed?hub_id=anon");
          const posts = feed.posts || [];
          nextLines = posts.length
            ? posts.slice(0, 3).map((post) => post.caption || post.moniker || "Shared look")
            : ["No shared looks yet. Open Commons to post or remix."];
        } else if (kind === "studio" || kind === "game") {
          nextLines = [kind === "studio" ? "Live picture layers" : "Live play world"];
        } else if (kind === "cinema") {
          const data = await hubApi<{ label?: string; jobs?: unknown[] }>(sessionUrl("studio/cinema"));
          nextLines = [data.label || "Cinema ready", `${(data.jobs || []).length} job(s) in the queue`];
        } else if (kind === "docs") {
          nextLines = ["Plain-language guides and the API.", "Search stays on the docs pages."];
        } else if (kind === "compute") {
          const status = await fetchComputeStatus();
          nextLines = [
            `${status.nodes.length} node(s)`,
            `${status.settlement.pending}/${status.settlement.batch_size} pending settlement`,
            status.shedder.paused_global ? "Dispatch paused" : "Dispatch open",
          ];
        } else if (kind === "guard") {
          const status = await fetchGuardStatus();
          nextLines = [status.latest?.gate || "OK", `${status.events} inspect(s) in the window`];
        } else if (kind === "tuner") {
          const status = await fetchTunerStatus();
          nextLines = [`${status.suggestions.length} suggestion(s) waiting`, status.approved ? "A person approved the last change" : "No approved change yet"];
        } else if (kind === "improve") {
          const data = await hubApi<{ plain?: string; items?: Array<{ title?: string }> }>("/api/improve/queue");
          nextLines = [data.plain || "Improvement queue is ready.", ...(data.items || []).slice(0, 3).map((item) => item.title || "Queued report")];
        }
        if (!cancelled) setLines(nextLines.length ? nextLines : ["Nothing live yet."]);
        if (!cancelled && (detail === "near" || expanded)) {
          const text = await summarizeLines(title, nextLines);
          if (!cancelled) setSummary(text);
        }
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : "Live state is unavailable.";
          setError(friendlyApiMessage(/api key|401|sign in/i.test(message) ? 401 : 0, null, message));
          setLines(["Live state is unavailable."]);
        }
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [kind, detail, expanded, tick, title, shouldFetch]);

  const showBody = detail !== "far" || expanded;
  const commons = kind === "social";

  return (
    <article
      ref={root}
      className={`overflow-hidden rounded-2xl border border-white/15 bg-slate-950/90 text-left text-white shadow-xl ${expanded ? "w-[min(28rem,80vw)]" : "w-52"}`}
    >
      <header className="flex items-center justify-between gap-2 border-b border-white/10 px-3 py-2">
        <div className="flex items-center gap-2">
          {kind === "characters" || kind === "souls" ? <AgentEye /> : null}
          <h3 className="text-xs font-medium">{title}</h3>
        </div>
        <span className="text-[10px] text-slate-300">live</span>
      </header>
      {showBody ? (
        <div className="space-y-2 p-3">
          {embed && kind === "studio" ? <AcademyKonvaLayers /> : null}
          {embed && kind === "game" && (detail === "near" || expanded) ? <PlayWorld title={title} /> : null}
          {embed && kind === "world" && (detail === "near" || expanded) ? <WorldCanvas soulName={title} /> : null}
          {kind === "world" && (!embed || (detail !== "near" && !expanded)) ? <HomePulse /> : null}
          {(kind === "characters" || kind === "souls") && agents.length
            ? agents.slice(0, expanded ? 4 : 2).map((agent) => <AgentStrip key={agent.soul_id} name={agent.name} />)
            : null}
          {kind === "souls" ? <MedallionAvatar state="idle" micLevel={0} size={48} label={title} /> : null}
          {kind === "academy" && trials ? (
            <p className="text-[11px] text-slate-300">
              {trials.trials.filter((row) => row.progress.status === "GRADUATED").length}/{trials.trials.length} trials done
            </p>
          ) : null}
          {kind === "guilds" && guilds ? (
            <p className="text-[11px] text-slate-300">{guilds.foundational_graduated ? "Academy complete" : "Finish Academy first"}</p>
          ) : null}
          {summary ? <p className="text-[11px] text-sky-200">{summary}</p> : null}
          {error ? (
            <button type="button" className="text-[11px] underline" onClick={() => setTick((value) => value + 1)}>
              Retry live state
            </button>
          ) : null}
          <ul className="space-y-1 text-[11px] text-slate-200">
            {lines.slice(0, expanded || detail === "near" ? 6 : 3).map((line) => (
              <li key={line} className="truncate">
                {line}
              </li>
            ))}
          </ul>
          {commons ? (
            <div className="flex flex-wrap gap-2 text-[10px]">
              <Link href="/commons" className="underline">
                Post or remix
              </Link>
              <Link href="/commons/consensus" className="underline">
                Consensus
              </Link>
            </div>
          ) : null}
          {href && expanded ? (
            <Link href={href} className="text-[10px] underline">
              Open {title}
            </Link>
          ) : null}
        </div>
      ) : (
        <p className="px-3 py-2 text-[11px] text-slate-300">{title}</p>
      )}
    </article>
  );
}
