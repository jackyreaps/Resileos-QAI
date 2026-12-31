"use client";

import Link from "next/link";

import { CAPABILITIES } from "@/lib/capabilities";

export function CapabilityMarquee() {
  const items = [...CAPABILITIES, ...CAPABILITIES];
  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-card/80 py-3" aria-label="What you can do">
      <div className="marquee-track px-3">
        {items.map((item, index) => (
          <Link
            key={`${item.id}-${index}`}
            href={item.href}
            className="whitespace-nowrap rounded-full border border-border bg-background px-3 py-1 text-xs hover:border-primary/40"
          >
            {item.title}
          </Link>
        ))}
      </div>
    </div>
  );
}
