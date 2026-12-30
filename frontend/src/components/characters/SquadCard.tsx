"use client";

export function SquadCard({
  members,
  lastStep,
  tick,
}: {
  members: string[];
  lastStep?: string;
  tick?: number;
}) {
  return (
    <article className="rounded-2xl border border-border bg-card p-4">
      <h2 className="text-sm font-medium">Squad</h2>
      <p className="mt-1 text-xs text-muted-foreground">
        {members.length ? members.join(" · ") : "No party formed"}
      </p>
      {lastStep ? (
        <p className="mt-2 text-xs">
          Last step {lastStep}
          {tick ? ` · update ${tick}` : ""}
        </p>
      ) : null}
    </article>
  );
}
