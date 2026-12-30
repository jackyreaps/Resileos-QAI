"use client";

import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import { api, sessionUrl } from "@/lib/api";
import { routeIntent } from "@/lib/intent";
import type { ChatReply, Checkpoint, Claim, Consolidation, Hop, LearnedProposal, ProofReceipt, TemplateRow, Triple } from "@/lib/types";
import { cn, plainToken, shortHash } from "@/lib/utils";

type Turn = {
  id: string;
  role: "user" | "assistant";
  text: string;
  reply?: ChatReply;
  crawl?: Record<string, unknown>;
};

type RecallRow = { subject?: string; relation?: string; obj?: string };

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

export function ChatWorkspace() {
  const searchParams = useSearchParams();
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [templates, setTemplates] = useState<TemplateRow[]>([]);
  const [hubUpdates, setHubUpdates] = useState<Consolidation[]>([]);
  const [timeline, setTimeline] = useState<Checkpoint[]>([]);
  const [triples, setTriples] = useState<Triple[]>([]);
  const [recallOpen, setRecallOpen] = useState(searchParams.get("recall") === "1");
  const [recallQuery, setRecallQuery] = useState("");
  const [serverRecallRows, setServerRecallRows] = useState<RecallRow[] | null>(null);
  const [inspectorTab, setInspectorTab] = useState<"hub" | "artifact" | "studio">("hub");
  const [hint, setHint] = useState("Try a sample question, paste a website, or drop in notes.");
  const [proposals, setProposals] = useState<LearnedProposal[]>([]);
  const [proof, setProof] = useState<ProofReceipt | null>(null);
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
  }, [turns, busy]);

  useEffect(() => {
    api<{ templates?: TemplateRow[] }>(sessionUrl("demo/templates"))
      .then(async (data) => {
        const rows = data.templates || [];
        setTemplates(rows);
        const updates: Consolidation[] = [];
        for (const row of rows) {
          try {
            const consolidation = await api<Consolidation>(sessionUrl(`demo/templates/${row.id}/consolidation`));
            updates.push(consolidation);
          } catch {
            /* omit a template whose consolidation is unavailable */
          }
        }
        setHubUpdates(updates);
      })
      .catch(() => setTemplates([]));
    api<{ checkpoints?: Checkpoint[] }>(sessionUrl("demo/timeline"))
      .then((data) => setTimeline(data.checkpoints || []))
      .catch(() => setTimeline([]));
    api<{ triples?: Triple[] }>(sessionUrl("demo"))
      .then((data) => setTriples(data.triples || []))
      .catch(() => setTriples([]));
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
    if (hasConflict) return ["Compare Both Sources", "Keep Newer Fact"];
    if (lastAssistant) return ["Verify & Share Proof", "Find Connected Facts", "Save Snapshot"];
    return ["Check a Website", "Explore Sample Knowledge", "Upload Notes or PDF", "Test a Contradiction"];
  }, [hasConflict, lastAssistant]);

  const append = useCallback((turn: Turn) => setTurns((rows) => [...rows, turn]), []);

  async function streamAsk(message: string) {
    const res = await fetch(sessionUrl("chat/stream"), {
      method: "POST",
      credentials: "same-origin",
      headers: { "content-type": "application/json", accept: "text/event-stream" },
      body: JSON.stringify({ message }),
    });
    if (!res.ok || !res.body) {
      const fallback = await api<ChatReply>(sessionUrl("demo/ask"), {
        method: "POST",
        body: JSON.stringify({ message, demo: true }),
      });
      return fallback;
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
          const event = JSON.parse(dataLine.slice(5).trim()) as ChatReply & { type?: string; content?: string };
          if (event.type === "token" && event.content) text += event.content;
          if (event.type === "final") finalReply = { ...event, reply_text: event.answer || text };
        } catch {
          /* ignore a partial SSE frame */
        }
      }
    }
    if (!proseOf(finalReply) && text) finalReply.reply_text = text;
    return finalReply;
  }

  async function send(raw: string) {
    const message = raw.trim();
    if (!message || busy) return;
    setBusy(true);
    setError("");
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
      } else if (intent === "learn") {
        const reply = await api<ChatReply>(sessionUrl("assist"), {
          method: "POST",
          body: JSON.stringify({ message }),
        });
        const packed = replyOf(reply);
        setProposals(packed.learned_proposals || packed.proposed_triples || []);
        append({
          id: crypto.randomUUID(),
          role: "assistant",
          text: proseOf(packed) || "I found candidate facts. Review them before anything is saved.",
          reply: packed,
        });
      } else {
        const reply = replyOf(await streamAsk(message));
        setProposals(reply.learned_proposals || reply.proposed_triples || []);
        append({
          id: crypto.randomUUID(),
          role: "assistant",
          text: proseOf(reply) || "No answer came back.",
          reply,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "The request failed.");
    } finally {
      setBusy(false);
    }
  }

  async function shareProof() {
    if (!lastAssistant) return;
    const data = await api<{ receipt?: ProofReceipt }>(sessionUrl("proof/share"), {
      method: "POST",
      body: JSON.stringify({ share: true, query: lastAssistant.reply?.query || turns.filter((t) => t.role === "user").at(-1)?.text, demo: true }),
    });
    if (data.receipt) setProof(data.receipt);
  }

  async function onChip(label: string) {
    if (label === "Check a Website") setInput("https://");
    if (label === "Explore Sample Knowledge") await send("Where is the company Alice works at located?");
    if (label === "Upload Notes or PDF") fileRef.current?.click();
    if (label === "Test a Contradiction") await send("What is the capital of France?");
    if (label === "Verify & Share Proof") await shareProof();
    if (label === "Find Connected Facts") setRecallOpen(true);
    if (label === "Save Snapshot") {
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
    if (label === "Compare Both Sources") setInspectorTab("artifact");
    if (label === "Keep Newer Fact") {
      setError("The sample world is read-only. Sign in to keep a newer fact in your own hub.");
    }
  }

  return (
    <div className="flex h-[calc(100vh-3.5rem)] min-h-0">
      {leftOpen ? (
        <aside className="hidden w-72 shrink-0 flex-col border-r border-border bg-card md:flex">
          <div className="border-b border-border p-4">
            <div className="text-sm font-medium">Hubs</div>
            <p className="text-xs text-muted-foreground">world:demo stays read-only</p>
          </div>
          <div className="flex-1 space-y-3 overflow-auto p-3">
            <div className="rounded-xl border border-border p-3">
              <div className="text-sm font-medium">Hub Updates</div>
              {hubUpdates.length ? (
                <ul className="mt-2 space-y-2 text-xs text-muted-foreground">
                  {hubUpdates.map((row) => (
                    <li key={row.template_id}>
                      {row.template_id}: {row.derived_count ?? "—"} connected{" "}
                      {row.derived_count === 1 ? "fact" : "facts"} from {row.triple_count ?? "—"} saved facts
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-muted-foreground">No consolidation data yet.</p>
              )}
            </div>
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
          <div className="flex items-center justify-between border-b border-border bg-accent/50 px-4 py-2 text-sm">
            <span>{hint}</span>
            <button type="button" className="text-xs text-muted-foreground" onClick={() => setHint("")}>
              Dismiss
            </button>
          </div>
        ) : null}
        <div ref={scroller} className="min-h-0 flex-1 space-y-4 overflow-auto p-4">
          {turns.length === 0 ? (
            <div className="mx-auto max-w-2xl rounded-3xl border border-dashed border-border p-8 text-center">
              <h1 className="text-2xl font-semibold">What do you want to check?</h1>
              <p className="mt-2 text-sm text-muted-foreground">Ask a question, paste a website, or drop in notes. Signed-out visitors can try the sample world.</p>
            </div>
          ) : null}
          {turns.map((turn) => (
            <article key={turn.id} className={cn("max-w-3xl rounded-2xl px-4 py-3", turn.role === "user" ? "ml-auto bg-primary text-primary-foreground" : "bg-card border border-border")}>
              <p className="whitespace-pre-wrap text-sm leading-6">{turn.text}</p>
              {turn.reply ? <ProofFold reply={replyOf(turn.reply)} onShare={shareProof} /> : null}
              {turn.reply && claimsOf(replyOf(turn.reply)).length >= 2 ? (
                <ConflictCard claims={claimsOf(replyOf(turn.reply))} />
              ) : null}
            </article>
          ))}
          {proposals.length ? (
            <div className="max-w-3xl rounded-2xl border border-border bg-card p-4">
              <div className="text-sm font-medium">+ Learned</div>
              <p className="text-xs text-muted-foreground">Review these candidate facts. Signed-out trials stay read-only.</p>
              <ul className="mt-2 space-y-2 text-sm">
                {proposals.map((row, index) => (
                  <li key={`${row.subject}-${index}`} className="rounded-xl bg-muted px-3 py-2">
                    {plainToken(row.subject)} · {row.relation} · {plainToken(row.obj)}
                  </li>
                ))}
              </ul>
              <div className="mt-3 flex gap-2">
                <Button size="sm" disabled>
                  Confirm
                </Button>
                <Button size="sm" variant="outline" disabled>
                  Edit
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setProposals([])}>
                  Undo
                </Button>
              </div>
              <p className="mt-2 text-xs text-muted-foreground">Sign in to save facts into your own hub. The sample world cannot be changed.</p>
            </div>
          ) : null}
          {proof ? (
            <div className="max-w-3xl rounded-2xl border border-border bg-card p-4 text-sm">
              Shared proof ready. <a className="text-primary underline" href="/proof">Open Proof Verifier</a>
              <pre className="mt-2 overflow-auto rounded-xl bg-muted p-3 font-mono text-xs">{JSON.stringify(proof, null, 2)}</pre>
            </div>
          ) : null}
          {error ? <p className="text-sm text-red-600">{error}</p> : null}
        </div>

        <div className="border-t border-border p-3">
          {timeline.length ? (
            <div className="mb-3 overflow-x-auto">
              <div className="mb-1 text-xs text-muted-foreground">Checkpoints</div>
              <div className="flex gap-2">
                {timeline.map((step) => (
                  <div key={step.checkpoint_hash} className="whitespace-nowrap rounded-lg border border-border px-2 py-1 font-mono text-[10px]" title={`${step.prev_checkpoint_hash} → ${step.checkpoint_hash}`}>
                    {shortHash(step.prev_checkpoint_hash)} → {shortHash(step.checkpoint_hash)}
                  </div>
                ))}
              </div>
            </div>
          ) : null}
          <div className="mb-2 flex flex-wrap gap-2">
            {chips.map((chip) => (
              <button key={chip} type="button" className="rounded-full border border-border bg-card px-3 py-1 text-xs hover:bg-muted" onClick={() => onChip(chip)}>
                {chip}
              </button>
            ))}
          </div>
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
              className="min-h-12 flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none"
            />
            <Button type="submit" disabled={busy}>
              {busy ? "Working…" : "Send"}
            </Button>
          </form>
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
        <aside className="hidden w-80 shrink-0 flex-col border-l border-border bg-card lg:flex">
          <div className="flex border-b border-border text-xs">
            {(
              [
                ["hub", "Live Hub & Memory"],
                ["artifact", "Artifact & Graph Preview"],
                ["studio", "Studio Bridge"],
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
              <ul className="space-y-2">
                {triples.map((row, index) => (
                  <li key={index} className="rounded-xl bg-muted px-3 py-2 text-xs">
                    {plainToken(row.subject)} · {row.relation} · {plainToken(row.obj)}
                  </li>
                ))}
              </ul>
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
              placeholder="Recall a saved fact"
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

function ProofFold({ reply, onShare }: { reply: ChatReply; onShare: () => void }) {
  const hops = hopsOf(reply);
  const latency = reply.latency_ms ?? reply.assist?.latency_ms;
  return (
    <details className="mt-3 rounded-xl bg-muted/70 p-3">
      <summary className="cursor-pointer text-xs font-medium">Inspect Hops & Proof</summary>
      <div className="mt-2 space-y-2 text-xs">
        {latency != null ? <div>Answered in {latency} ms</div> : null}
        {hops.length ? <div>{hops.length} hops</div> : null}
        {hops.map((hop, index) => (
          <div key={index} className="rounded-lg bg-card px-2 py-1">
            {hop.label || `${plainToken(hop.subject)} · ${hop.relation} · ${plainToken(hop.obj)}`}
            {hop.provenance ? (
              <span className="ml-2 rounded-full bg-accent px-2 py-0.5">
                {hop.provenance === "RETROFITTED_FOLK" ? "RETROFITTED_FOLK" : hop.provenance === "LEARNED_STRUCTURAL" ? "LEARNED_STRUCTURAL" : hop.provenance}
              </span>
            ) : null}
          </div>
        ))}
        <Button size="sm" variant="outline" onClick={onShare}>
          Share Verified Proof
        </Button>
      </div>
    </details>
  );
}

function ConflictCard({ claims }: { claims: Claim[] }) {
  return (
    <div className="mt-3 grid gap-2 sm:grid-cols-2">
      {claims.slice(0, 2).map((claim, index) => (
        <div key={index} className="rounded-xl border border-border bg-card p-3 text-xs">
          <div className="font-medium">{claim.label || plainToken(claim.obj)}</div>
          <div className="text-muted-foreground">
            {(claim.valid_from || claim.valid_to) ? `${claim.valid_from || "…"} → ${claim.valid_to || "…"}` : "undated"}
          </div>
          <div className="mt-1">
            {(claim.provenance || "LEARNED_STRUCTURAL") + " · " + (claim.source || "saved fact")}
          </div>
        </div>
      ))}
      <p className="sm:col-span-2 text-xs text-muted-foreground">
        The sample world and signed-out trials cannot pick a winner. Sign in to resolve a conflict in your own hub.
      </p>
    </div>
  );
}
