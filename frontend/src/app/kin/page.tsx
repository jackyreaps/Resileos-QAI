"use client";

import { motion } from "motion/react";

import { GradientAscii } from "@/components/visual/GradientAscii";

const ROLES = [
  { name: "Titanos", blurb: "The exact-memory engine. It answers from stored facts, lists every match, or says it does not know." },
  { name: "Hercules", blurb: "Keeps live telemetry for verified truths and helical cycles. It does not replace Titanos." },
  { name: "Iris", blurb: "Watches metrics and flags. It does not answer user facts." },
  { name: "Metis", blurb: "Turns an Iris report into policy. It does not learn world facts." },
  { name: "Apollo", blurb: "Sets success criteria and proof. Muse and Atlas work as bounded helpers under Apollo." },
];

export default function KinPage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-4 py-10">
      <GradientAscii className="rounded-2xl bg-slate-950 p-3" />
      <header>
        <h1 className="text-3xl font-semibold">Helpers</h1>
        <p className="mt-2 max-w-2xl text-muted-foreground">
          These are standing roles around the engine. Everyday names come first. The older role names stay here so old links still land.
        </p>
      </header>
      <section id="structure" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">How the roles sit together</h2>
        <p className="mt-2 text-sm text-muted-foreground">Memory answers facts. Other roles watch, plan, or help. They do not invent saved facts.</p>
      </section>
      <section id="pantheon" className="space-y-2">
        <h2 className="text-lg font-medium">Role map</h2>
      </section>
      <div id="kin" className="grid gap-4 md:grid-cols-2">
        {ROLES.map((role, index) => (
          <motion.article
            key={role.name}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
            className="rounded-2xl border border-border bg-card p-5"
          >
            <h2 className="text-lg font-medium">{role.name}</h2>
            <p className="mt-2 text-sm text-muted-foreground">{role.blurb}</p>
            {role.name === "Apollo" ? (
              <ul className="mt-3 space-y-1 text-sm">
                <li>Muse — creative helper under Apollo</li>
                <li>Atlas — capacity helper under Apollo</li>
              </ul>
            ) : null}
          </motion.article>
        ))}
      </div>
      <section id="demi-gods" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Load-on-demand helpers</h2>
        <p className="mt-2 text-sm text-muted-foreground">These helpers run a check and then step aside. They are not a language model.</p>
      </section>
      <section id="studio" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Studio and Forge</h2>
        <p id="forge" className="mt-2 text-sm text-muted-foreground">
          Studio can work with pictures and worlds you already have. If no picture provider is set, Forge says it is unavailable and invents no link.
        </p>
      </section>
    </main>
  );
}
