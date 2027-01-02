"use client";

import Link from "next/link";

import { StudioDataProvider, useStudioData } from "@/components/studio/studio-data";

function SidebarInner() {
  const { templates, error } = useStudioData();
  return (
    <aside className="rounded-2xl border border-border bg-card p-4">
      <h2 className="text-sm font-medium">Hubs</h2>
      <p className="mt-2 text-sm">
        <Link href="/studio/cinema" className="text-primary underline-offset-4 hover:underline">
          Cinema dock
        </Link>
      </p>
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
      <ul className="mt-3 space-y-2 text-sm">
        <li className="rounded-xl bg-muted px-3 py-2">world:demo</li>
        {templates.map((tpl) => (
          <li key={tpl.id} className="rounded-xl bg-muted px-3 py-2">
            {tpl.title}
          </li>
        ))}
      </ul>
    </aside>
  );
}

export default function StudioSidebarPage() {
  return (
    <StudioDataProvider>
      <SidebarInner />
    </StudioDataProvider>
  );
}
