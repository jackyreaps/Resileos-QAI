"use client";

import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";

import { AnimatePresence, motion } from "motion/react";
import NumberFlow from "@number-flow/react";

import { MessageScroller } from "@/components/chat/MessageScroller";
import { LiveAppWindow } from "@/components/spatial/LiveAppWindow";
import { TrialBanner } from "@/components/trial-banner";
import { Button } from "@/components/ui/button";
import { LiquidSurface } from "@/components/visual/LiquidSurface";
import { GoldenSpiral } from "@/components/visual/GoldenSpiral";
import { PulseLottie } from "@/components/visual/PulseLottie";
import { TetherDiorama } from "@/components/dimension/TetherDiorama";
import { HubUpdatesCard } from "@/components/workspace/HubUpdatesCard";
import { api, sessionUrl } from "@/lib/api";
import { csrfHeaders, loadSession } from "@/lib/session";
import { routeIntent } from "@/lib/intent";
import type {
  ChatReply,
  Checkpoint,
  Claim,
  Hop,
  LearnFeedback,
  LearnedProposal,
  ProofReceipt,
  SourceChip,
  TemplateRow,
  Triple,
} from "@/lib/types";
import { cn, plainToken } from "@/lib/utils";

type Turn = {
  id: string;
  role: "user" | "assistant";
  text: string;
  reply?: ChatReply;
  crawl?: Record<string, unknown>;
};

type RecallRow = { subject?: string; relation?: string; obj?: string };

type Toast = {
  pill: string;
  feedback: LearnFeedback;
};

function replyOf(data: ChatReply | null | undefined): ChatReply {
  const assist = data?.assist || {};
  return { ...assist, ...data, assist };
}

function proseOf(data: ChatReply): string {
  return String(data.reply_text || data.value || data.answer || data.assist?.reply_text || "").trim();
}

function hopsOf(data: ChatReply): Hop[] {
  const hops = data.hops || data.assist?.hops;
  if (Array.isArray(hops) && hops.length) return hops;
  const path = data.path || data.assist?.path;
  if (Array.isArray(path)) {
    return path.map((row, index) =>
      typeof row === "string" ? { hop: index + 1, label: row } : { hop: index + 1, ...row },
    );
  }
  return [];
}

function claimsOf(data: ChatReply): Claim[] {
  const claims = data.claims || data.conflict?.claims || data.assist?.claims || [];
  if (claims.length >= 2) return claims.slice(0, 2);
  return claims;
}

function sourcesOf(data: ChatReply): SourceChip[] {
  const rows = data.sources || data.assist?.sources || data.search?.results || data.assist?.search?.results || [];
  return rows.filter((row) => row && row.url);
}

function plainProvenance(value: string | undefined): string {
  if (value === "LEARNED_STRUCTURAL") return "Saved fact";
  if (value === "RETROFITTED_FOLK") return "Needs a check";
  if (value === "UNVERIFIED_EXTERNAL") return "From the web";
  return value || "Saved fact";
}

export function ChatWorkspace() {
  const searchParams = useSearchParams();
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("Working…");
  const [error, setError] = useState("");
  const [templates, setTemplates] = useState<TemplateRow[]>([]);
  const [conversations, setConversations] = useState<Array<{ id?: string; title?: string }>>([]);
  const [timeline, setTimeline] = useState<Checkpoint[]>([]);
  const [triples, setTriples] = useState<Triple[]>([]);
  const [recallOpen, setRecallOpen] = useState(searchParams.get("recall") === "1");
  const [recallQuery, setRecallQuery] = useState("");
  const [serverRecallRows, setServerRecallRows] = useState<RecallRow[] | null>(null);
  const [inspectorTab, setInspectorTab] = useState<"hub" | "artifact" | "studio">("hub");
  const [hint, setHint] = useState("Ask a question. If it isn't saved, I'll search the web and show the pages.");
  const [proposals, setProposals] = useState<LearnedProposal[]>([]);
  const [toast, setToast] = useState<Toast | null>(null);
  const [proof, setProof] = useState<ProofReceipt | null>(null);
  const [savedNote, setSavedNote] = useState("");
  const scroller = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const lastAssistant = [...turns].reverse().find((turn) => turn.role === "assistant");
  const lastReply = lastAssistant?.reply ? replyOf(lastAssistant.reply) : null;
  const conflict = lastReply ? claimsOf(lastReply) : [];
  const hasConflict = (lastReply?.status || "").toUpperCase() === "CONFLICT" || conflict.length >= 2;

  const scrollToEnd = useEffectEvent(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  });

  useEffect(() => {
    scrollToEnd();
  }, [turns, busy, proposals, toast]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      try {
        const saved = JSON.parse(window.localStorage.getItem("resileos.chat.draft") || "null") as { input?: string; turns?: Turn[] } | null;
        if (saved?.input) setInput(saved.input);
        if (saved?.turns?.length) setTurns(saved.turns);
      } catch {
        /* ignore */
      }
      const ask = searchParams.get("ask");
      if (ask) setInput(ask);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [searchParams]);

  useEffect(() => {
    window.localStorage.setItem("resileos.chat.draft", JSON.stringify({ input, turns: turns.slice(-40) }));
  }, [input, turns]);

  useEffect(() => {
    api<{ templates?: TemplateRow[] }>(sessionUrl("demo/templates"))
      .then(async (data) => {
        setTemplates(data.templates || []);
      })
      .catch(() => setTemplates([]));
    api<{ checkpoints?: Checkpoint[] }>(sessionUrl("demo/timeline"))
      .then((data) => setTimeline(data.checkpoints || []))
      .catch(() => setTimeline([]));
    api<{ triples?: Triple[] }>(sessionUrl("demo"))
      .then((data) => setTriples(data.triples || []))
      .catch(() => setTriples([]));
    loadSession()
      .then(async (me) => {
        if (!me.signed_in || !me.email) return;
        const data = await api<{ conversations?: Array<{ id?: string; title?: string }> }>(
          sessionUrl(`conversations?username=${encodeURIComponent(me.email)}&hub_id=anon`),
        );
        setConversations(data.conversations || []);
      })
      .catch(() => setConversations([]));
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const meta = event.metaKey || event.ctrlKey;
      if (meta && event.key.toLowerCase() === "b") {
        event.preventDefault();
        setLeftOpen((value) => !value);
      }
      if (meta && event.key.toLowerCase() === "i") {
        event.preventDefault();
        setRightOpen((value) => !value);
      }
      if (meta && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setRecallOpen(true);
      }
      if (event.key === "Escape") setRecallOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const localRecallRows = useMemo(() => {
    const needle = recallQuery.trim().toLowerCase();
    return triples
      .filter((row) => JSON.stringify(row).toLowerCase().includes(needle))
      .slice(0, 8)
      .map((row) => ({ subject: row.subject, relation: row.relation, obj: row.obj }));
  }, [recallQuery, triples]);
  const recallRows = serverRecallRows ?? localRecallRows;

  useEffect(() => {
    if (!recallOpen) return;
    const needle = recallQuery.trim();
    if (!needle) return;
    const timer = window.setTimeout(() => {
      api<{ triples?: RecallRow[] }>(sessionUrl(`demo/prefix?q=${encodeURIComponent(recallQuery)}`))
        .then((data) => {
          if (data.triples?.length) setServerRecallRows(data.triples);
        })
        .catch(() => undefined);
    }, 50);
    return () => window.clearTimeout(timer);
  }, [recallOpen, recallQuery]);

  const chips = useMemo(() => {
    if (hasConflict) return ["Compare both answers", "Keep the newer fact"];
    if (lastReply?.save_offer || lastReply?.from_web) return ["Search the web", "Save a page", "Ask a sample question"];
    if (lastAssistant) return ["Share a proof", "Find related facts", "Save a snapshot"];
    return ["Ask a sample question", "Search the web", "Paste notes", "Try a contradiction"];
  }, [hasConflict, lastAssistant, lastReply]);

  const append = useCallback((turn: Turn) => setTurns((rows) => [...rows, turn]), []);

  function historyPayload() {
    return turns.slice(-10).map((turn) => ({ role: turn.role, content: turn.text }));
  }

  async function streamAsk(message: string) {
    const res = await fetch(sessionUrl("chat/stream"), {
      method: "POST",
      credentials: "same-origin",
      headers: await csrfHeaders({ "content-type": "application/json", accept: "text/event-stream" }, "POST"),
      body: JSON.stringify({ message, history: historyPayload() }),
    });
    if (!res.ok || !res.body) {
      return api<ChatReply>(sessionUrl("assist"), {
        method: "POST",
        body: JSON.stringify({ message, history: historyPayload() }),
      });
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let text = "";
    let finalReply: ChatReply = {};
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const chunks = buffer.split("\n\n");
      buffer = chunks.pop() || "";
      for (const chunk of chunks) {
        const dataLine = chunk.split("\n").find((line) => line.startsWith("data:"));
        if (!dataLine) continue;
        try {
          const event = JSON.parse(dataLine.slice(5).trim()) as ChatReply & {
            type?: string;
            content?: string;
            label?: string;
          };
          if (event.type === "step" && event.label) setBusyLabel(event.label);
          if (event.type === "token" && event.content) text += event.content;
          if (event.type === "final") {
            finalReply = { ...event, ...(event.assist || {}), reply_text: event.answer || text, assist: event.assist };
          }
        } catch {
          /* ignore a partial SSE frame */
        }
      }
    }
    if (!proseOf(finalReply) && text) finalReply.reply_text = text;
    return finalReply;
  }

  function showLearnToast(reply: ChatReply) {
    const feedback = reply.learn_feedback || reply.assist?.learn_feedback;
    const nextProposals = reply.learned_proposals || reply.proposed_triples || [];
    setProposals(nextProposals);
    if (feedback?.wrote) {
      setToast({
        pill: feedback.pill || "+ Learned",
        feedback,
      });
    } else {
      setToast(null);
    }
  }

  async function send(raw: string) {
    const message = raw.trim();
    if (!message || busy) return;
    setBusy(true);
    setBusyLabel("Checking what's saved…");
    setError("");
    setSavedNote("");
    setInput("");
    append({ id: crypto.randomUUID(), role: "user", text: message });
    try {
      const intent = routeIntent(message);
      if (intent === "crawl") {
        const crawl = await api<Record<string, unknown>>(sessionUrl("demo/crawl"), {
          method: "POST",
          body: JSON.stringify({ url: message }),
        });
        append({
          id: crypto.randomUUID(),
          role: "assistant",
          text: String(crawl.detail || crawl.claim || crawl.reply_text || "Checked that page without saving anything."),
          crawl,
        });
      } else {
        const reply = replyOf(intent === "learn" ? await api<ChatReply>(sessionUrl("assist"), {
          method: "POST",
          body: JSON.stringify({ message, history: historyPayload() }),
        }) : await streamAsk(message));
        showLearnToast(reply);
        append({
          id: crypto.randomUUID(),
          role: "assistant",
          text: proseOf(reply) || "I don't have that saved — searching the web…",
          reply,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "The request failed.");
    } finally {
      setBusy(false);
      setBusyLabel("Working…");
    }
  }

  async function shareProof() {
    if (!lastAssistant) return;
    const data = await api<{ receipt?: ProofReceipt }>(sessionUrl("proof/share"), {
      method: "POST",
      body: JSON.stringify({
        share: true,
        query: lastAssistant.reply?.query || turns.filter((t) => t.role === "user").at(-1)?.text,
        demo: true,
      }),
    });
    if (data.receipt) setProof(data.receipt);
  }

  async function saveWeb(source: SourceChip) {
    try {
      await api(sessionUrl("memory/confirm"), {
        method: "POST",
        body: JSON.stringify({
          hub_id: "anon",
          from_web: true,
          user_approved: true,
          url: source.url,
          title: source.title,
          snippet: source.snippet,
          query: lastReply?.query || lastReply?.search?.query || "",
          relation: "cites",
          obj: source.title || source.url,
        }),
      });
      setSavedNote("Saved this page. It stays marked as from the web.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save that page.");
    }
  }

  async function confirmProposal(row: LearnedProposal) {
    try {
      await api(sessionUrl("memory/confirm"), {
        method: "POST",
        body: JSON.stringify({
          hub_id: "anon",
          relation: row.relation,
          obj: row.obj,
          subject: row.subject,
        }),
      });
      setSavedNote("Saved after you confirmed.");
      setToast({
        pill: "+ Learned",
        feedback: { wrote: true, undo: true, relation: row.relation, obj: row.obj, subject: row.subject, hub_id: "anon" },
      });
      setProposals([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save that fact.");
    }
  }

  async function editProposal(row: LearnedProposal) {
    const next = window.prompt("Edit this fact", row.obj || "");
    if (next == null) return;
    const value = next.trim();
    if (!value) return;
    if (row.confirm_allowed === false) {
      setProposals((items) => items.map((item) => (item === row ? { ...item, obj: value } : item)));
      return;
    }
    try {
      await api(sessionUrl("memory"), {
        method: "PUT",
        body: JSON.stringify({
          hub_id: "anon",
          relation: row.relation,
          obj: row.obj,
          new_obj: value,
        }),
      });
      setSavedNote("Updated the saved fact.");
    } catch {
      setProposals((items) => items.map((item) => (item === row ? { ...item, obj: value } : item)));
    }
  }

  async function forgetFact(feedback: LearnFeedback) {
    const params = new URLSearchParams({
      hub_id: feedback.hub_id || "anon",
      relation: feedback.relation || "",
      obj: feedback.obj || "",
    });
    try {
      await api(sessionUrl(`memory?${params.toString()}`), { method: "DELETE" });
      setSavedNote("Forgot that fact.");
    } catch {
      setSavedNote("Removed from this chat.");
    }
    setToast(null);
    setProposals([]);
  }

  async function onChip(label: string) {
    if (label === "Search the web") setInput("Search the web for ");
    if (label === "Ask a sample question") await send("Where is the company Alice works at located?");
    if (label === "Paste notes") fileRef.current?.click();
    if (label === "Try a contradiction") await send("What is the capital of France?");
    if (label === "Share a proof") await shareProof();
    if (label === "Find related facts") setRecallOpen(true);
    if (label === "Save a snapshot") {
      const res = await fetch(sessionUrl("demo/export"), { credentials: "same-origin" });
      if (!res.ok) {
        setError("Could not export the sample snapshot.");
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "demo.rslz";
      link.click();
      URL.revokeObjectURL(url);
    }
    if (label === "Compare both answers") setInspectorTab("artifact");
    if (label === "Keep the newer fact") {
      setError("The sample world is read-only. Confirm a fact in your own notes to keep it.");
    }
    if (label === "Save a page") {
      const first = lastReply ? sourcesOf(lastReply)[0] : undefined;
      if (first) await saveWeb(first);
    }
  }

  return (
    <div className="relative flex h-[calc(100dvh-3.5rem)] min-h-0 flex-col md:flex-row">
      <div className="flex gap-2 border-b border-border p-2 md:hidden">
        <Button size="sm" variant="outline" type="button" onClick={() => setLeftOpen((value) => !value)}>Chats</Button>
        <Button size="sm" variant="outline" type="button" onClick={() => setRightOpen((value) => !value)}>Inspector</Button>
      </div>
      {leftOpen ? (
        <aside className={`${leftOpen ? "flex" : "hidden"} w-72 shrink-0 flex-col border-r border-border bg-card max-md:absolute max-md:inset-y-0 max-md:left-0 max-md:z-30 md:flex`}>
          <div className="border-b border-border p-4">
            <div className="text-sm font-medium">Your hubs</div>
            <p className="text-xs text-muted-foreground">The sample world stays read-only</p>
          </div>
          <div className="flex-1 space-y-3 overflow-auto p-3">
            <HubUpdatesCard hubId="anon" />
            {conversations.length ? (
              <div className="space-y-2">
                <div className="text-xs font-medium text-muted-foreground">Saved chats</div>
                {conversations.slice(0, 6).map((row) => (
                  <a key={row.id || row.title} href={`/chat?conversation=${encodeURIComponent(row.id || "")}`} className="block rounded-xl border border-border p-3 text-sm hover:bg-muted">
                    {row.title || row.id}
                  </a>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">Saved chats appear here after you sign in.</p>
            )}
            {templates.map((tpl) => (
              <a key={tpl.id} href={`/chat?template=${tpl.id}`} className="block rounded-xl border border-border p-3 hover:bg-muted">
                <div className="text-sm font-medium">{tpl.title}</div>
                {tpl.triple_count != null ? <div className="text-xs text-muted-foreground">{tpl.triple_count} facts</div> : null}
              </a>
            ))}
          </div>
        </aside>
      ) : null}

      <section className="flex min-w-0 flex-1 flex-col">
        {hint ? (
          <div className="flex items-center justify-between gap-3 border-b border-border bg-accent/50 px-4 py-2 text-sm">
            <span>{hint}</span>
            <button type="button" className="text-xs text-muted-foreground" onClick={() => setHint("")}>
              Dismiss
            </button>
          </div>
        ) : null}
        <MessageScroller>
          {turns.length === 0 ? (
            <div className="mx-auto max-w-2xl rounded-3xl border border-dashed border-border p-6 text-center sm:p-8">
              <h1 className="text-2xl font-semibold">What do you want to know?</h1>
              <p className="mt-2 text-sm text-muted-foreground">
                Ask a question, paste a website, or drop in notes. If it isn&apos;t saved, Chat searches the web and shows the pages.
              </p>
            </div>
          ) : null}
          <AnimatePresence initial={false}>
          {turns.map((turn) => {
            const reply = turn.reply ? replyOf(turn.reply) : null;
            const sources = reply ? sourcesOf(reply) : [];
            return (
              <motion.article
                key={turn.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className={cn(
                  "max-w-3xl rounded-2xl px-4 py-3",
                  turn.role === "user" ? "ml-auto bg-primary text-primary-foreground" : "border border-border bg-card",
                )}
              >
                <p className="whitespace-pre-wrap text-sm leading-6">{turn.text}</p>
                {reply?.from_web || sources.length ? (
                  <p className="mt-2 text-xs text-muted-foreground">From the web · not a saved fact</p>
                ) : null}
                {sources.length ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {sources.map((source) => (
                      <div key={source.url} className="flex max-w-full items-center gap-2 rounded-full border border-border bg-muted px-3 py-1 text-xs">
                        <a className="truncate text-primary underline" href={source.url} target="_blank" rel="noreferrer">
                          {source.title || source.url}
                        </a>
                        <button type="button" className="shrink-0 font-medium" onClick={() => source.url && void saveWeb(source)}>
                          Save this
                        </button>
                      </div>
                    ))}
                  </div>
                ) : null}
                {reply ? <DetailsFold reply={reply} onShare={shareProof} /> : null}
                {reply && claimsOf(reply).length >= 2 ? <ConflictCard claims={claimsOf(reply)} /> : null}
              </motion.article>
            );
          })}
          </AnimatePresence>
          {busy ? <PulseLottie label={busyLabel} /> : null}
          {toast ? (
            <div className="max-w-3xl rounded-2xl border border-border bg-card p-4 shadow-sm">
              <div className="text-sm font-medium">{toast.pill}</div>
              <p className="mt-1 text-sm">
                {plainToken(toast.feedback.subject)} {plainToken(toast.feedback.relation)} {plainToken(toast.feedback.obj)}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {toast.feedback.needs_confirmation ? (
                  <Button size="sm" onClick={() => void confirmProposal(toast.feedback)}>
                    Confirm
                  </Button>
                ) : null}
                <Button size="sm" variant="outline" onClick={() => void editProposal(toast.feedback)}>
                  Edit
                </Button>
                <Button size="sm" variant="ghost" onClick={() => void forgetFact(toast.feedback)}>
                  {toast.feedback.undo ? "Undo" : "Forget"}
                </Button>
              </div>
            </div>
          ) : null}
          {proposals.length ? (
            <div className="max-w-3xl rounded-2xl border border-border bg-card p-4">
              <div className="text-sm font-medium">+ Learned</div>
              <p className="text-xs text-muted-foreground">Review these before anything is saved.</p>
              <ul className="mt-2 space-y-2 text-sm">
                {proposals.map((row, index) => (
                  <li key={`${row.subject}-${index}`} className="rounded-xl bg-muted px-3 py-2">
                    <div>
                      {plainToken(row.subject)} · {plainToken(row.relation)} · {plainToken(row.obj)}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <Button size="sm" onClick={() => void confirmProposal(row)}>
                        Confirm
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => void editProposal(row)}>
                        Edit
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setProposals((items) => items.filter((item) => item !== row))}>
                        Forget
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
              <div className="mt-3">
                <Button size="sm" variant="ghost" onClick={() => { setProposals([]); setToast(null); }}>
                  Undo
                </Button>
              </div>
            </div>
          ) : null}
          {proof ? (
            <div className="max-w-3xl rounded-2xl border border-border bg-card p-4 text-sm">
              Shared receipt ready.{" "}
              <a className="text-primary underline" href="/proof">
                Open the receipt checker
              </a>
              {" · "}
              <a className="text-primary underline" href="/files">
                My files
              </a>
              <details className="mt-2">
                <summary className="cursor-pointer text-xs">Details</summary>
                <pre className="mt-2 overflow-auto rounded-xl bg-muted p-3 font-mono text-xs">{JSON.stringify(proof, null, 2)}</pre>
              </details>
            </div>
          ) : null}
          {savedNote ? <p className="text-sm text-muted-foreground">{savedNote}</p> : null}
          {error ? <TrialBanner message={error} /> : null}
        </MessageScroller>

        <div className="border-t border-border p-3">
          {timeline.length ? (
            <details className="mb-3">
              <summary className="cursor-pointer text-xs text-muted-foreground">Details</summary>
              <div className="mt-2 flex gap-2 overflow-x-auto">
                {timeline.map((step) => (
                  <button
                    key={step.checkpoint_hash}
                    type="button"
                    className="whitespace-nowrap rounded-lg border border-border px-2 py-1 text-[10px]"
                    onClick={() => setHint(`Checkpoint ${step.summary || "saved snapshot"}. Rewind keeps the sample world read-only.`)}
                  >
                    {step.summary || "Saved snapshot"}
                  </button>
                ))}
              </div>
            </details>
          ) : null}
          <div className="mb-2 flex flex-wrap gap-2">
            {chips.map((chip) => (
              <button
                key={chip}
                type="button"
                className="rounded-full border border-border bg-card px-3 py-1 text-xs hover:bg-muted"
                onClick={() => void onChip(chip)}
              >
                {chip}
              </button>
            ))}
          </div>
          <LiquidSurface>
          <form
            className="glass flex items-end gap-2 rounded-2xl border border-border p-2"
            onSubmit={(event) => {
              event.preventDefault();
              void send(input);
            }}
          >
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask a question, paste a website, or drop in notes"
              data-coach="chat-ask"
              className="min-h-12 flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none"
            />
            <Button type="submit" variant="glow" disabled={busy}>
              {busy ? busyLabel : "Send"}
            </Button>
          </form>
          </LiquidSurface>
          <input
            ref={fileRef}
            type="file"
            accept=".txt,.md,.pdf"
            className="hidden"
            onChange={async (event) => {
              const file = event.target.files?.[0];
              if (!file) return;
              const text = await file.text();
              setInput(text.slice(0, 4000));
            }}
          />
        </div>
      </section>

      {rightOpen ? (
        <aside className="flex w-80 shrink-0 flex-col border-l border-border bg-card max-lg:absolute max-lg:inset-y-0 max-lg:right-0 max-lg:z-30 lg:flex">
          <div className="flex border-b border-border text-xs">
            {(
              [
                ["hub", "Saved facts"],
                ["artifact", "How it connects"],
                ["studio", "Studio"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                className={cn("flex-1 px-2 py-3", inspectorTab === id ? "bg-muted font-medium" : "text-muted-foreground")}
                onClick={() => setInspectorTab(id)}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="flex-1 overflow-auto p-3 text-sm">
            {inspectorTab === "hub" ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <GoldenSpiral className="h-8 w-8" />
                  <NumberFlow value={triples.length} /> saved facts
                </div>
                <LiveAppWindow kind="chat" title="Chat" detail="near" />
                <TetherDiorama
                  title="Evidence chain"
                  steps={[
                    { id: "residual", label: "residual hash" },
                    { id: "scene", label: "scene graph hash" },
                    { id: "render", label: "render hash" },
                  ]}
                />
                <ul className="space-y-2">
                  {triples.map((row, index) => (
                    <li key={index} className="rounded-xl bg-muted px-3 py-2 text-xs">
                      <label className="flex items-start gap-2">
                        <input type="checkbox" defaultChecked />
                        <span>{plainToken(row.subject)} · {row.relation} · {plainToken(row.obj)}</span>
                      </label>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {inspectorTab === "artifact" ? (
              <div className="space-y-2">
                {triples.map((row, index) => (
                  <div key={index} className="rounded-xl border border-border p-2 text-xs">
                    {plainToken(row.subject)} → {row.relation} → {plainToken(row.obj)}
                  </div>
                ))}
              </div>
            ) : null}
            {inspectorTab === "studio" ? (
              <p className="text-muted-foreground">
                Open Studio to rearrange panels and inspect the same sample graph.{" "}
                <a className="text-primary underline" href="/studio">
                  Go to Studio
                </a>
              </p>
            ) : null}
          </div>
        </aside>
      ) : null}

      {recallOpen ? (
        <div className="fixed inset-0 z-50 bg-black/40 p-4" onClick={() => setRecallOpen(false)}>
          <div className="glass mx-auto mt-24 max-w-lg rounded-2xl border border-border p-3" onClick={(event) => event.stopPropagation()}>
            <input
              autoFocus
              value={recallQuery}
              onChange={(event) => {
                setRecallQuery(event.target.value);
                setServerRecallRows(null);
              }}
              placeholder="Find a saved fact"
              className="w-full rounded-xl border border-border bg-transparent px-3 py-2 text-sm outline-none"
            />
            <ul className="mt-2 max-h-72 overflow-auto">
              {recallRows.map((row, index) => (
                <li key={index}>
                  <button
                    type="button"
                    className="w-full rounded-xl px-3 py-2 text-left text-sm hover:bg-muted"
                    onClick={() => {
                      setRecallOpen(false);
                      setInput(`${plainToken(row.subject)} ${row.relation} ${plainToken(row.obj)}`);
                    }}
                  >
                    {plainToken(row.subject)} · {row.relation} · {plainToken(row.obj)}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function DetailsFold({ reply, onShare }: { reply: ChatReply; onShare: () => void }) {
  const hops = hopsOf(reply);
  const latency = reply.latency_ms ?? reply.assist?.latency_ms;
  return (
    <details className="mt-3 rounded-xl bg-muted/70 p-3 transition-[height] duration-300">
      <summary className="cursor-pointer text-xs font-medium">Details</summary>
      <div className="mt-2 space-y-2 text-xs">
        {latency != null ? <div>Answered in {latency} ms</div> : null}
        {hops.length ? <div>{hops.length} steps</div> : null}
        {hops.map((hop, index) => (
          <div key={index} className="rounded-lg bg-card px-2 py-1">
            {hop.label || `${plainToken(hop.subject)} · ${hop.relation} · ${plainToken(hop.obj)}`}
            {hop.provenance ? <span className="ml-2 rounded-full bg-accent px-2 py-0.5">{plainProvenance(hop.provenance)}</span> : null}
          </div>
        ))}
        <Button size="sm" variant="outline" onClick={onShare}>
          Share proof
        </Button>
      </div>
    </details>
  );
}

function ConflictCard({ claims }: { claims: Claim[] }) {
  const [picked, setPicked] = useState("");
  return (
    <div className="mt-3 grid gap-2 sm:grid-cols-2">
      {claims.slice(0, 2).map((claim, index) => (
        <div key={index} className="rounded-xl border border-border bg-card p-3 text-xs">
          <div className="font-medium">{claim.label || plainToken(claim.obj)}</div>
          <div className="text-muted-foreground">
            {claim.valid_from || claim.valid_to ? `${claim.valid_from || "…"} → ${claim.valid_to || "…"}` : "No date saved"}
          </div>
          <div className="mt-1">{plainProvenance(claim.provenance) + " · " + (claim.source || "saved fact")}</div>
          <Button size="sm" variant="outline" className="mt-2" type="button" onClick={() => setPicked(claim.label || plainToken(claim.obj) || `claim-${index}`)}>
            Keep this one
          </Button>
        </div>
      ))}
      <p className="text-xs text-muted-foreground sm:col-span-2">
        Two saved facts disagree. Chat will not pick a winner.{picked ? ` You marked “${picked}” to review.` : ""}
      </p>
    </div>
  );
}
