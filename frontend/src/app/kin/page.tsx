"use client";

import { motion } from "motion/react";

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
      <header>
        <h1 className="text-3xl font-semibold">Kin</h1>
        <p className="mt-2 max-w-2xl text-muted-foreground">
          Kin are standing roles around the engine. Muse and Atlas stay helpers under Apollo. They are not extra top-level Kin.
        </p>
      </header>
      <div className="grid gap-4 md:grid-cols-2">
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
    </main>
  );
}
