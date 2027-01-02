"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { AgentStrip } from "@/components/characters/AgentStrip";
import { CredentialSetupModal } from "@/components/characters/CredentialSetupModal";
import { SquadCard } from "@/components/characters/SquadCard";
import { CommitmentCard } from "@/components/party/CommitmentCard";
import { TaskPlanApprovalCard } from "@/components/characters/TaskPlanApprovalCard";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { subscribeOverlay, approvalNeeded, conflictRaised, stateChange, stepDone, taintChanged } from "@/lib/overlay/bus";
import { EMPTY_OVERLAY, reduceOverlay, speakKokoroHint, type OverlaySnapshot } from "@/lib/overlay/manager";

const TIERS = ["2d_medallion", "2d_articulated", "25d_physics", "3d_high_fidelity"] as const;

type AgentRow = {
  soul_id: string;
  name: string;
  role_title?: string;
  default_tier?: string;
  required_obols?: { slot_id: string; human_label: string }[];
  unbound_obols?: string[];
  bound_obols?: string[];
};

type PendingApproval = {
  task_id: string;
  action: string;
  expires_at: number;
};

export default function CharactersPage() {
  const [agents, setAgents] = useState<AgentRow[]>([]);
  const [selected, setSelected] = useState<string>("");
  const [error, setError] = useState("");
  const [overlay, setOverlay] = useState<OverlaySnapshot>(EMPTY_OVERLAY);
  const [modal, setModal] = useState<{ slotId: string; label: string } | null>(null);
  const [pending, setPending] = useState<PendingApproval | null>(null);
  const [party, setParty] = useState<string[]>([]);
  const [lastStep, setLastStep] = useState("");
  const [plan, setPlan] = useState<{ intent?: string; routed_soul_id?: string | null; formed?: boolean }>({});

  const current = useMemo(() => agents.find((row) => row.soul_id === selected) || agents[0], [agents, selected]);

  const load = useCallback(async () => {
    const payload = await api<{ agents?: AgentRow[] }>("/api/agents");
    const rows = payload.agents || [];
    setAgents(rows);
    setSelected((value) => value || rows[0]?.soul_id || "");
  }, []);

  useEffect(() => {
    let cancelled = false;
    api<{ agents?: AgentRow[] }>("/api/agents")
      .then((payload) => {
        if (cancelled) return;
        const rows = payload.agents || [];
        setAgents(rows);
        setSelected((value) => value || rows[0]?.soul_id || "");
        setError("");
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    return subscribeOverlay((event) => {
      setOverlay((prev) => reduceOverlay(prev, event));
      if (event.type === "state_change" && event.hint) speakKokoroHint(event.hint);
    });
  }, []);

  async function createAgent(blueprintId: string) {
    await api("/api/agents", { method: "POST", body: JSON.stringify({ blueprint_id: blueprintId }) });
    await load();
    stateChange(selected, "created", "Character ready");
  }

  async function setTier(tier: string) {
    if (!current) return;
    await api(`/api/souls/${encodeURIComponent(current.soul_id)}`, {
      method: "PUT",
      body: JSON.stringify({ default_tier: tier }),
    });
    await load();
    stateChange(current.soul_id, "tier", `Render tier ${tier}`);
  }

  async function runTask(action: string) {
    if (!current) return;
    const result = await api<Record<string, unknown>>(`/api/agents/${encodeURIComponent(current.soul_id)}/tasks`, {
      method: "POST",
      body: JSON.stringify({ action, domain: action === "monid_runner" ? "api.monid.ai" : undefined }),
    });
    if (result.status === "AWAITING_APPROVAL") {
      const taskId = String(result.task_id || "");
      const expires = Number(result.expires_at || Date.now() / 1000 + 300);
      setPending({ task_id: taskId, action, expires_at: expires });
      approvalNeeded(current.soul_id, result);
      return;
    }
    const taint = typeof result.taint === "string" ? result.taint : null;
    taintChanged(current.soul_id, taint);
    const status = String(result.status || "");
    if (status === "ABSTAIN" || status === "CONFLICT" || result.reason === "incomplete_residual" || result.reason === "render_invented_structure" || result.reason === "upscale_invented_structure") {
      conflictRaised(current.soul_id);
    }
    stepDone(current.soul_id, result);
    setLastStep(String(result.status || action));
  }

  async function decide(decision: "approve" | "decline") {
    if (!current || !pending) return;
    const result = await api<Record<string, unknown>>(
      `/api/agents/${encodeURIComponent(current.soul_id)}/tasks/${encodeURIComponent(pending.task_id)}/approval`,
      { method: "POST", body: JSON.stringify({ decision }) },
    );
    setPending(null);
    stepDone(current.soul_id, result);
    setLastStep(String(result.status || decision));
  }

  return (
    <>
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Characters</h1>
        <p className="mt-2 text-muted-foreground">
          Souls keep a signed charter. Credentials stay in the vault. Gated writes wait for a five-minute approval.
        </p>
      </header>
      {error ? <p className="text-sm text-red-600">{error}</p> : null}

      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={() => createAgent("research_fact_audit")}>
          Add research analyst
        </Button>
        <Button type="button" variant="outline" onClick={() => createAgent("3d_studio_director")}>
          Add studio director
        </Button>
      </div>

      <div className="grid gap-3">
        {agents.map((agent) => (
          <button key={agent.soul_id} type="button" className="text-left" onClick={() => setSelected(agent.soul_id)}>
            <AgentStrip
              name={agent.name}
              taint={agent.soul_id === current?.soul_id ? overlay.taint : null}
              blink={agent.soul_id === current?.soul_id ? overlay.eye.blink : false}
              widen={agent.soul_id === current?.soul_id ? overlay.eye.widen : false}
              red={agent.soul_id === current?.soul_id ? overlay.eye.red : false}
            />
          </button>
        ))}
      </div>

      {current ? (
        <section className="grid gap-4 md:grid-cols-[1.2fr_0.8fr]">
          <article className="rounded-2xl border border-border bg-card p-5">
            <h2 className="text-lg font-medium">{current.name}</h2>
            <p className="text-sm text-muted-foreground">{current.role_title}</p>
            <div className="mt-4 flex items-center gap-2" aria-label="Render tier">
              {TIERS.map((tier) => (
                <button
                  key={tier}
                  type="button"
                  title={tier}
                  onClick={() => setTier(tier)}
                  className={`h-3 w-3 rounded-full border ${
                    current.default_tier === tier ? "border-primary bg-primary" : "border-border bg-muted"
                  }`}
                />
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {(current.required_obols || []).map((obol) => (
                <Button
                  key={obol.slot_id}
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setModal({ slotId: obol.slot_id, label: obol.human_label })}
                >
                  {current.bound_obols?.includes(obol.slot_id) ? "Rebind" : "Bind"} {obol.human_label}
                </Button>
              ))}
              <Button type="button" size="sm" data-coach="agents-task" onClick={() => runTask(current.role_title?.includes("Studio") ? "preview_scene" : "monid_runner")}>
                Run read
              </Button>
              {current.role_title?.includes("Studio") ? (
                <Button type="button" size="sm" variant="secondary" onClick={() => runTask("export_asset")}>
                  Export asset
                </Button>
              ) : null}
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={async () => {
                  const exported = await api(`/api/agents/${encodeURIComponent(current.soul_id)}/export`, { method: "POST" });
                  const blob = new Blob([JSON.stringify(exported, null, 2)], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = url;
                  link.download = `${current.soul_id}.rslz`;
                  link.click();
                  URL.revokeObjectURL(url);
                }}
              >
                Export .rslz
              </Button>
            </div>
          </article>
          <div className="grid gap-4">
            <CommitmentCard />
            <SquadCard members={party} lastStep={lastStep} tick={overlay.squadTick} plan={plan} />
            {overlay.hint ? <p className="text-xs text-muted-foreground">{overlay.hint}</p> : null}
            {pending ? (
              <TaskPlanApprovalCard
                action={pending.action}
                expiresAt={pending.expires_at}
                onApprove={() => decide("approve")}
                onEdit={() => setPending(null)}
                onDecline={() => decide("decline")}
              />
            ) : null}
            <Button
              type="button"
              variant="outline"
              onClick={async () => {
                if (agents.length < 2) return;
                const members = agents.slice(0, 2).map((row) => row.soul_id);
                try {
                  await api(`/api/agents/${encodeURIComponent(members[0])}/party`, {
                    method: "POST",
                    body: JSON.stringify({ members }),
                  });
                  setParty(members);
                  try {
                    window.localStorage.setItem("resileos.party", JSON.stringify(members));
                  } catch {
                    /* private mode */
                  }
                  const nextPlan = await api<{ intent?: string; routed_soul_id?: string | null; formed?: boolean }>(
                    `/api/agents/${encodeURIComponent(members[0])}/party/plan?intent=fact_audit`,
                  );
                  setPlan(nextPlan);
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Party refused");
                }
              }}
            >
              Form party
            </Button>
          </div>
        </section>
      ) : null}

      <CredentialSetupModal
        open={Boolean(modal)}
        slotId={modal?.slotId || ""}
        label={modal?.label || ""}
        onClose={() => setModal(null)}
        onBind={async (secret) => {
          if (!current || !modal) return;
          await api(`/api/agents/${encodeURIComponent(current.soul_id)}/credentials`, {
            method: "POST",
            body: JSON.stringify({ name: modal.slotId, secret }),
          });
          await load();
        }}
      />
    </main>
    </>
  );
}
