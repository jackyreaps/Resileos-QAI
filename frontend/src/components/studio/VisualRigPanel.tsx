"use client";

import { useEffect, useState } from "react";

import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";
import { CausticPrism } from "@/components/caustic/CausticPrism";
import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { Button } from "@/components/ui/button";
import { LiquidMetalBadge } from "@/components/visual/LiquidMetalBadge";
import { api } from "@/lib/api";
import { loadCommitment, renderCap } from "@/lib/commitment";
import { learningToast } from "@/lib/overlay/bus";
import { listSouls, type SoulRecord } from "@/lib/souls";
import { costumeSharePayload, RENDER_TIERS, tierAllowed, type CostumePack } from "@/lib/visual-rig";

type SoulView = SoulRecord & {
  wardrobe?: CostumePack[];
  equipped_costume?: string | null;
};

export function VisualRigPanel({ soulId }: { soulId?: string }) {
  const [souls, setSouls] = useState<SoulView[]>([]);
  const [selected, setSelected] = useState(soulId || "");
  const [cap, setCap] = useState("3d_high_fidelity");
  const [error, setError] = useState("");
  const [share, setShare] = useState("");

  const current = souls.find((row) => row.soul_id === selected) || souls[0];

  async function load() {
    setError("");
    try {
      const listed = await listSouls();
      const detailed = await Promise.all(
        listed.souls.map(async (row) => {
          try {
            return await api<SoulView>(`/api/souls/${encodeURIComponent(row.soul_id)}`);
          } catch {
            return row;
          }
        }),
      );
      setSouls(detailed);
      setSelected((value) => value || soulId || detailed[0]?.soul_id || "");
      const commitment = await loadCommitment();
      setCap(renderCap(commitment));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load picture styles.");
    }
  }

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      void load();
    });
    return () => window.cancelAnimationFrame(frame);
    // Load once per Soul. Retry is a button.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [soulId]);

  async function swap(tier: string) {
    if (!current) return;
    if (!tierAllowed(tier, cap)) {
      setError("This commitment tier cannot use that picture style yet.");
      return;
    }
    try {
      const next = await api<SoulView>(`/api/souls/${encodeURIComponent(current.soul_id)}`, {
        method: "PUT",
        body: JSON.stringify({ default_tier: tier }),
      });
      setSouls((rows) => rows.map((row) => (row.soul_id === next.soul_id ? { ...row, ...next } : row)));
      learningToast("Picture style swapped", RENDER_TIERS.find((row) => row.id === tier)?.label || tier);
      await api(`/api/hub/anon/studio/signal`, {
        method: "POST",
        body: JSON.stringify({
          modality: "medallion_avatar",
          character_anchor: current.character_anchor || "default",
          signal: "KEEP",
          render_tier: tier,
          equipped_costume: current.equipped_costume,
        }),
      }).catch(() => undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not swap the picture style.");
    }
  }

  async function equip(costumeId: string | null) {
    if (!current) return;
    try {
      const next = await api<SoulView>(`/api/souls/${encodeURIComponent(current.soul_id)}`, {
        method: "PUT",
        body: JSON.stringify({ equipped_costume: costumeId }),
      });
      setSouls((rows) => rows.map((row) => (row.soul_id === next.soul_id ? { ...row, ...next } : row)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change the costume.");
    }
  }

  return (
    <section className="relative overflow-hidden rounded-2xl border border-border bg-card p-4" data-coach="studio-rig">
      <CausticPrism className="pointer-events-none absolute inset-0 h-full w-full opacity-30" />
      <div className="relative">
      <h2 className="text-sm font-medium">Picture style and costumes</h2>
      <div className="mt-2">
        <LiquidMetalBadge label={current?.default_tier || "Picture style"} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        Hot-swap the visual rig. Costume packs share a Styx-safe descriptor: no pixels and no secrets.
      </p>
      {souls.length > 1 ? (
        <select
          className="mt-3 rounded-xl border border-border bg-background px-2 py-1 text-xs"
          value={current?.soul_id || ""}
          onChange={(event) => setSelected(event.target.value)}
        >
          {souls.map((row) => (
            <option key={row.soul_id} value={row.soul_id}>
              {row.name}
            </option>
          ))}
        </select>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-2">
        {RENDER_TIERS.map((tier) => {
          const allowed = tierAllowed(tier.id, cap);
          const active = current?.default_tier === tier.id;
          return (
            <button
              key={tier.id}
              type="button"
              disabled={!allowed}
              onClick={() => void swap(tier.id)}
              className={`rounded-full px-3 py-1 text-xs ${active ? "bg-primary text-primary-foreground" : "bg-muted"} ${allowed ? "" : "opacity-40"}`}
              title={allowed ? tier.blurb : "Locked by commitment tier"}
            >
              {tier.label}
            </button>
          );
        })}
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-[auto_1fr]">
        <MedallionAvatar state="idle" micLevel={0} size={72} label={current?.name || "Soul"} />
        <AcademyKonvaLayers />
      </div>
      <ul className="mt-3 space-y-2">
        {(current?.wardrobe || []).map((pack) => (
          <li key={pack.costume_id} className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-medium">{pack.label || pack.costume_id}</span>
            <Button type="button" size="sm" variant="outline" onClick={() => void equip(pack.costume_id)}>
              {current?.equipped_costume === pack.costume_id ? "Wearing" : "Wear"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={async () => {
                const payload = costumeSharePayload(pack);
                setShare(payload);
                try {
                  await navigator.clipboard.writeText(payload);
                  learningToast("Costume pack copied", "Safe to share. No secrets inside.");
                } catch {
                  learningToast("Copy the pack below", "Clipboard is blocked in this browser.");
                }
              }}
            >
              Share pack
            </Button>
          </li>
        ))}
      </ul>
      {current?.equipped_costume ? (
        <Button type="button" size="sm" variant="ghost" className="mt-2" onClick={() => void equip(null)}>
          Take costume off
        </Button>
      ) : null}
      {share ? <pre className="mt-3 overflow-auto rounded-xl bg-muted p-2 text-[10px]">{share}</pre> : null}
      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => {
            const design = {
              soul: current?.soul_id,
              tier: current?.default_tier,
              costume: current?.equipped_costume,
            };
            const blob = new Blob([`# Studio design\n\n\`\`\`json\n${JSON.stringify(design, null, 2)}\n\`\`\`\n`], { type: "text/markdown" });
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = "design.md";
            link.click();
            URL.revokeObjectURL(url);
          }}
        >
          Export design
        </Button>
      </div>
      {error ? (
        <p className="mt-2 text-xs text-red-600">
          {error}{" "}
          <button type="button" className="underline" onClick={() => void load()}>
            Retry
          </button>
        </p>
      ) : null}
      </div>
    </section>
  );
}
