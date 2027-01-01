"use client";

import { useState } from "react";

export function Accordion({ items }: { items: Array<{ title: string; body: string }> }) {
  const [open, setOpen] = useState(items[0]?.title || "");
  return (
    <div className="space-y-2">
      {items.map((item) => {
        const active = open === item.title;
        return (
          <div key={item.title} className="overflow-hidden rounded-2xl border border-border bg-card">
            <button type="button" className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-medium" onClick={() => setOpen(active ? "" : item.title)}>
              {item.title}
              <span>{active ? "–" : "+"}</span>
            </button>
            <div className={`grid transition-[grid-template-rows] duration-300 ${active ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
              <p className="overflow-hidden px-4 pb-3 text-sm text-muted-foreground">{item.body}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
