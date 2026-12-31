import Link from "next/link";

import { AdminGate } from "@/components/admin/AdminGate";

const CARDS = [
  { href: "/admin/reports", title: "Reports", blurb: "Upgrade proposals waiting for review, and what was applied automatically." },
  { href: "/admin/operator", title: "Operator", blurb: "Watch a run step by step, see evidence, and save or restore checkpoints." },
  { href: "/admin/knowledge", title: "Knowledge", blurb: "Add facts from text, check a fact, and look at what is saved." },
  { href: "/admin/diagnostics", title: "Diagnostics", blurb: "Service status and raw tool checks." },
];

export default function AdminPage() {
  return (
    <AdminGate>
      <div className="grid gap-3 md:grid-cols-2">
        {CARDS.map((card) => (
          <Link key={card.href} href={card.href} className="rounded-2xl border border-border bg-card p-5">
            <h2 className="font-medium">{card.title}</h2>
            <p className="mt-2 text-sm text-muted-foreground">{card.blurb}</p>
          </Link>
        ))}
      </div>
    </AdminGate>
  );
}
