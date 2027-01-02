"use client";

import { AlertTriangle, CheckCircle, Clock } from "lucide-react";

export type SquadTask = {
  task_id: string;
  soul_name: string;
  action: string;
  status: "pending" | "running" | "completed" | "blocked" | "awaiting_approval";
  taint?: string;
};

export function SquadCard({
  members,
  lastStep,
  tick,
  tasks,
  plan,
}: {
  members: string[];
  lastStep?: string;
  tick?: number;
  tasks?: SquadTask[];
  plan?: { intent?: string; routed_soul_id?: string | null; formed?: boolean };
}) {
  const rows =
    tasks && tasks.length
      ? tasks
      : members.map((name, index) => ({
          task_id: `${name}-${index}`,
          soul_name: name,
          action: lastStep || "waiting",
          status: (lastStep ? "completed" : "pending") as SquadTask["status"],
          taint: undefined,
        }));

  return (
    <article className="rounded-2xl border border-border bg-card p-4">
      <h2 className="text-sm font-medium">Squad progress</h2>
      <p className="mt-1 text-xs text-muted-foreground">
        {members.length ? members.join(" · ") : "No party formed"}
        {plan?.formed ? ` · routed ${plan.routed_soul_id || "none"} for ${plan.intent || "fact audit"}` : ""}
      </p>
      <ul className="mt-3 space-y-2">
        {rows.map((task) => (
          <li key={task.task_id} className="flex items-center gap-2 text-xs">
            {task.status === "completed" ? <CheckCircle className="h-3 w-3 text-green-500" /> : null}
            {task.status === "running" ? <Clock className="h-3 w-3 animate-pulse text-blue-500" /> : null}
            {task.status === "awaiting_approval" || task.status === "blocked" ? (
              <AlertTriangle className={`h-3 w-3 ${task.status === "blocked" ? "text-red-500" : "text-yellow-500"}`} />
            ) : null}
            {task.status === "pending" ? <Clock className="h-3 w-3 text-muted-foreground" /> : null}
            <span className="font-medium">{task.soul_name}</span>
            <span className="text-muted-foreground">{task.action}</span>
            {task.taint === "UNVERIFIED_EXTERNAL" ? (
              <span className="rounded-full bg-muted px-1.5 py-0.5 text-[9px]">unverified</span>
            ) : null}
          </li>
        ))}
      </ul>
      {lastStep ? (
        <p className="mt-2 text-xs">
          Last step {lastStep}
          {tick ? ` · update ${tick}` : ""}
        </p>
      ) : null}
    </article>
  );
}
