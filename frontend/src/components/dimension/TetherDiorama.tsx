"use client";

export function TetherDiorama({
  title,
  steps,
}: {
  title: string;
  steps: Array<{ id: string; label: string }>;
}) {
  return (
    <section className="tether-diorama rounded-3xl border border-border bg-slate-950 p-5 text-white" data-testid="tether-diorama">
      <h2 className="text-sm font-medium">{title}</h2>
      <div className="relative mt-6 grid gap-8 md:grid-cols-2">
        <div className="space-y-2">
          <p className="text-[10px] uppercase tracking-wide text-slate-400">Flat view</p>
          {steps.map((step) => (
            <div key={`flat-${step.id}`} data-tether={step.id} className="rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs">
              {step.label}
            </div>
          ))}
        </div>
        <div className="space-y-2 md:translate-y-[-12px] md:rotate-x-12">
          <p className="text-[10px] uppercase tracking-wide text-cyan-200">Raised view</p>
          {steps.map((step) => (
            <div key={`depth-${step.id}`} className="rounded-xl border border-cyan-300/40 bg-cyan-400/10 px-3 py-2 text-xs shadow-[0_0_18px_rgba(45,212,191,0.25)]">
              {step.label}
            </div>
          ))}
        </div>
        <svg className="pointer-events-none absolute inset-0 hidden h-full w-full md:block" aria-hidden>
          {steps.map((step, index) => (
            <line
              key={step.id}
              x1="28%"
              y1={`${28 + index * 18}%`}
              x2="72%"
              y2={`${22 + index * 18}%`}
              stroke="rgba(45,212,191,0.7)"
              strokeWidth="1.5"
            />
          ))}
        </svg>
      </div>
    </section>
  );
}
