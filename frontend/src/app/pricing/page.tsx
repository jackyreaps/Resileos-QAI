"use client";

import { useState } from "react";
import NumberFlow from "@number-flow/react";

import { BorderBeam } from "@/components/ui/border-beam";
import { Button } from "@/components/ui/button";
import { csrfHeaders } from "@/lib/session";

const PLANS = [
  {
    name: "Free",
    price: 0,
    period: "to start",
    checkout: "",
    items: ["Signed-in Chat session", "Downloadable .rslz memory", "No programmatic X-API-Key"],
  },
  {
    name: "Plus",
    price: 20,
    period: "/ mo",
    checkout: "plus",
    items: ["Hosted multi-hub memory", "Downloadable .rslz snapshots", "No programmatic X-API-Key"],
  },
  {
    name: "Pro API",
    price: 79,
    period: "/ mo",
    checkout: "pro_api",
    items: ["Chat plus X-API-Key", "Programmatic access", "Metered overage when configured"],
  },
];

export default function PricingPage() {
  const [message, setMessage] = useState("");

  async function checkout(plan: string) {
    setMessage("Opening Stripe Checkout…");
    try {
      const res = await fetch("/api/create-checkout-session", {
        method: "POST",
        credentials: "same-origin",
        headers: await csrfHeaders({ "content-type": "application/json" }, "POST"),
        body: JSON.stringify({ plan }),
      });
      const data = (await res.json().catch(() => ({}))) as { detail?: string; url?: string };
      if (!res.ok || !data.url) {
        setMessage(typeof data.detail === "string" ? data.detail : "Checkout is not configured in this preview.");
        return;
      }
      window.location.assign(data.url);
    } catch {
      setMessage("Checkout is unavailable right now.");
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-10">
      <header>
        <h1 id="pricing" className="text-3xl font-semibold">Pricing</h1>
        <p id="start" className="mt-2 max-w-2xl text-muted-foreground">
          Start free. Plus is $20/mo for hosted memory. Pro API is $79/mo and is the plan that unlocks a programmatic key. A $5 credit pack is a one-time add-on.
          Free includes 500 steps a day. Plus includes 20,000 steps a month. Pro API includes 100,000 steps a month.
        </p>
      </header>
      <div className="grid gap-4 md:grid-cols-3">
        {PLANS.map((plan) => {
          const card = (
            <article className="rounded-2xl border border-border bg-card p-5">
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
              {plan.checkout ? (
                <Button className="mt-4" type="button" onClick={() => checkout(plan.checkout)}>
                  Checkout with Stripe
                </Button>
              ) : null}
            </article>
          );
          return plan.name === "Plus" ? <BorderBeam key={plan.name}>{card}</BorderBeam> : <div key={plan.name}>{card}</div>;
        })}
      </div>
      <section className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">$5 credit pack</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          One-time top-up: $<NumberFlow value={5} /> for <NumberFlow value={10000} /> state_steps and{" "}
          <NumberFlow value={250} /> hdrift_escalations. The balance does not expire and does not unlock X-API-Key.
        </p>
        <Button className="mt-4" type="button" onClick={() => checkout("topup_5")}>
          Buy credit pack
        </Button>
      </section>
      {message ? <p className="text-sm text-muted-foreground">{message}</p> : null}
    </main>
  );
}
