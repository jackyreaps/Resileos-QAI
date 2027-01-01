"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { ShareAxes } from "@/components/hubs/ShareAxes";
import { Button } from "@/components/ui/button";
import { api, sessionUrl } from "@/lib/api";
import type { TemplateRow, Triple } from "@/lib/types";
import { plainToken } from "@/lib/utils";

export default function HubsPage() {
  const [demo, setDemo] = useState<{ facts?: number; triples?: Triple[]; world?: string } | null>(null);
  const [templates, setTemplates] = useState<TemplateRow[]>([]);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  useEffect(() => {
    Promise.all([
      api<{ facts?: number; triples?: Triple[]; world?: string }>(sessionUrl("demo")),
      api<{ templates?: TemplateRow[] }>(sessionUrl("demo/templates")),
    ])
      .then(([hub, list]) => {
        setDemo(hub);
        setTemplates(list.templates || []);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  async function exportTemplate(id: string) {
    const res = await fetch(sessionUrl(`demo/templates/${id}/export`), { credentials: "same-origin" });
    if (!res.ok) {
      setNote("Export is unavailable right now.");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${id}.rslz`;
    link.click();
    URL.revokeObjectURL(url);
  }

  async function forkTemplate(id: string) {
    try {
      await api(sessionUrl(`demo/templates/${id}/fork`), {
        method: "POST",
        body: JSON.stringify({ hub_id: "anon" }),
      });
      setNote("Forked into your hub.");
    } catch (err) {
      setNote(err instanceof Error ? err.message : "Sign in to fork a starter template into your hub.");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Hubs & Templates</h1>
        <p className="mt-2 text-muted-foreground">Browse the read-only sample world and four starter memories. Forking needs a signed-in account.</p>
        <p className="mt-2 text-sm">
          <Link href="/commons" className="text-primary underline">Open Commons</Link>
          {" · "}
          <Link href="/commons/consensus" className="text-primary underline">See hub agreement</Link>
        </p>
      </header>
      <ShareAxes hubId="anon" soulId="anon" />
      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      {note ? <p className="text-sm text-muted-foreground">{note}</p> : null}

      <section className="rounded-2xl border border-border bg-card p-5">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-medium">Sample world</h2>
            <p className="text-sm text-muted-foreground">{demo?.world || "world:demo"} · read-only</p>
          </div>
          <Button asChild>
            <Link href="/chat">Open in Chat</Link>
          </Button>
        </div>
        {demo?.facts != null ? <p className="mt-3 text-sm">{demo.facts} saved facts</p> : null}
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {(demo?.triples || []).map((row, index) => (
            <li key={index} className="rounded-xl bg-muted px-3 py-2 text-sm">
              {plainToken(row.subject)} · {row.relation} · {plainToken(row.obj)}
            </li>
          ))}
        </ul>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        {templates.map((tpl) => (
          <article key={tpl.id} className="rounded-2xl border border-border bg-card p-5">
            <h2 className="text-lg font-medium">{tpl.title}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{tpl.summary}</p>
            <p className="mt-3 text-xs text-muted-foreground">
              {tpl.triple_count != null ? `${tpl.triple_count} facts` : null}
              {tpl.triple_count != null && tpl.snapshot_bytes != null ? " · " : null}
              {tpl.snapshot_bytes != null ? `${tpl.snapshot_bytes} bytes` : null}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button asChild size="sm">
                <Link href={`/chat?template=${tpl.id}`}>Open in Chat</Link>
              </Button>
              <Button size="sm" variant="outline" onClick={() => exportTemplate(tpl.id)}>
                Export .rslz
              </Button>
              <Button size="sm" variant="secondary" onClick={() => forkTemplate(tpl.id)}>
                Fork into My Hub
              </Button>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}
