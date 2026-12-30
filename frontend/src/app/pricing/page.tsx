"use client";

import NumberFlow from "@number-flow/react";

const PLANS = [
  {
    name: "Free",
    price: 0,
    period: "to start",
    items: ["Signed-in Chat session", "Downloadable .rslz memory", "No programmatic X-API-Key"],
  },
  {
    name: "Plus",
    price: 20,
    period: "/ mo",
    items: ["Hosted multi-hub memory", "Downloadable .rslz snapshots", "No programmatic X-API-Key"],
  },
  {
    name: "Pro API",
    price: 79,
    period: "/ mo",
    items: ["Chat plus X-API-Key", "Programmatic access", "Metered overage when configured"],
  },
];

export default function PricingPage() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Pricing</h1>
        <p className="mt-2 max-w-2xl text-muted-foreground">
          Start free in Chat. Plus is $20/mo. Pro API is $79/mo and is the plan that unlocks X-API-Key. A $5 credit pack is a one-time add-on.
        </p>
      </header>
      <div className="grid gap-4 md:grid-cols-3">
        {PLANS.map((plan) => (
          <article key={plan.name} className="rounded-2xl border border-border bg-card p-5">
            <h2 className="text-lg font-medium">{plan.name}</h2>
            <div className="mt-3 flex items-end gap-1 text-4xl font-semibold">
              $<NumberFlow value={plan.price} />
              <span className="pb-1 text-sm font-normal text-muted-foreground">{plan.period}</span>
            </div>
            <ul className="mt-4 space-y-2 text-sm text-muted-foreground">
              {plan.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </article>
        ))}
      </div>
      <section className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">$5 credit pack</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          One-time <span className="font-medium text-foreground">topup_5</span>: $
          <NumberFlow value={5} /> for <NumberFlow value={10000} /> state_steps and <NumberFlow value={250} /> hdrift_escalations.
          The balance does not expire and does not unlock X-API-Key.
        </p>
      </section>
    </main>
  );
}
