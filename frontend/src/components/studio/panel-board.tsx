"use client";

import { DragDropProvider } from "@dnd-kit/react";
import { useSortable } from "@dnd-kit/react/sortable";
import { useEffect, useOptimistic, useState } from "react";

import { GraphCanvas } from "@/components/studio/graph-canvas";
import type { Triple } from "@/lib/types";

const INITIAL = [
  { id: "graph", title: "Hub graph" },
  { id: "facts", title: "Saved facts" },
  { id: "frames", title: "World frames" },
];

function SortablePanel({
  id,
  index,
  title,
  children,
}: {
  id: string;
  index: number;
  title: string;
  children: React.ReactNode;
}) {
  const { ref, isDragging } = useSortable({ id, index });
  return (
    <section
      ref={ref}
      className="rounded-2xl border border-border bg-card p-4"
      style={{ opacity: isDragging ? 0.7 : 1 }}
    >
      <h2 className="mb-3 text-sm font-medium">{title}</h2>
      {children}
    </section>
  );
}

export function PanelBoard({ triples }: { triples: Triple[] }) {
  const [panels, setPanels] = useState(INITIAL);
  const [optimistic, setOptimistic] = useOptimistic(panels);
  const [history, setHistory] = useState<typeof INITIAL[]>([INITIAL]);
  const [cursor, setCursor] = useState(0);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      try {
        const saved = JSON.parse(window.localStorage.getItem("resileos.studio.panels") || "null") as typeof INITIAL | null;
        if (saved?.length) {
          setPanels(saved);
          setHistory([saved]);
        }
      } catch {
        /* ignore */
      }
    });
    return () => window.cancelAnimationFrame(frame);
  }, []);

  function commit(next: typeof INITIAL) {
    setPanels(next);
    setOptimistic(next);
    setHistory((prev) => [...prev.slice(0, cursor + 1), next]);
    setCursor((value) => value + 1);
    window.localStorage.setItem("resileos.studio.panels", JSON.stringify(next));
  }

  return (
    <DragDropProvider
      onDragEnd={(event) => {
        const from = optimistic.findIndex((panel) => panel.id === event.operation.source?.id);
        const to = optimistic.findIndex((panel) => panel.id === event.operation.target?.id);
        if (from < 0 || to < 0 || from === to) return;
        const next = [...optimistic];
        const [moved] = next.splice(from, 1);
        next.splice(to, 0, moved);
        commit(next);
      }}
    >
      <div className="mb-3 flex gap-2">
        <button
          type="button"
          className="rounded-full border border-border px-3 py-1 text-xs"
          disabled={cursor === 0}
          onClick={() => {
            const next = history[cursor - 1];
            if (!next) return;
            setCursor(cursor - 1);
            setPanels(next);
            setOptimistic(next);
          }}
        >
          Undo
        </button>
        <button
          type="button"
          className="rounded-full border border-border px-3 py-1 text-xs"
          disabled={cursor >= history.length - 1}
          onClick={() => {
            const next = history[cursor + 1];
            if (!next) return;
            setCursor(cursor + 1);
            setPanels(next);
            setOptimistic(next);
          }}
        >
          Redo
        </button>
      </div>
      <div className="grid gap-4">
        {optimistic.map((panel, index) => (
          <SortablePanel key={panel.id} id={panel.id} index={index} title={panel.title}>
            {panel.id === "graph" ? <GraphCanvas triples={triples} /> : null}
            {panel.id === "facts" ? (
              <ul className="space-y-2 text-sm">
                {triples.map((row, i) => (
                  <li key={i} className="rounded-xl bg-muted px-3 py-2">
                    {String(row.subject || "").replace(/^world:/, "")} · {row.relation} · {String(row.obj || "").replace(/^world:/, "")}
                  </li>
                ))}
              </ul>
            ) : null}
            {panel.id === "frames" ? (
              <p className="text-sm text-muted-foreground">
                Frames stay tied to the live sample graph. Open Chat to ask a question against the same memory.
              </p>
            ) : null}
          </SortablePanel>
        ))}
      </div>
    </DragDropProvider>
  );
}
