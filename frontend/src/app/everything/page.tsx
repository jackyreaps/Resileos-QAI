import Link from "next/link";

import { capabilitiesByGroup } from "@/lib/capabilities";

export default function EverythingPage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-10 px-4 py-10">
      <header className="space-y-3">
        <p className="text-sm font-medium text-primary">Everything Resileos can do</p>
        <h1 className="text-4xl font-semibold tracking-tight">What you can do here</h1>
        <p className="max-w-2xl text-muted-foreground">
          Organized by the job, not by internal names. If something is only a preview, or still coming, the card says so.
        </p>
      </header>
      {capabilitiesByGroup().map(({ group, items }) => (
        <section key={group} className="space-y-3">
          <h2 className="text-2xl font-semibold">{group}</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {items.map((item) => (
              <article key={item.id} className="rounded-2xl border border-border bg-card p-5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-medium">{item.title}</h3>
                  <span className="text-xs text-muted-foreground">
                    {item.status === "live" ? "Ready" : item.status === "preview" ? "Preview" : "Coming soon"}
                  </span>
                </div>
                <p className="mt-2 text-sm text-muted-foreground">{item.blurb}</p>
                <Link href={item.href} className="mt-3 inline-block text-sm text-primary underline">
                  {item.status === "soon" ? "Read the note" : "Open"}
                </Link>
              </article>
            ))}
          </div>
        </section>
      ))}
    </main>
  );
}
