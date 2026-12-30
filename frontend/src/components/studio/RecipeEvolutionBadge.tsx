"use client";

import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { HubUpdatesPayload } from "@/lib/types";

export function RecipeEvolutionBadge({ hubId = "anon" }: { hubId?: string }) {
  const [data, setData] = useState<HubUpdatesPayload | null>(null);
  const [reset, setReset] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<HubUpdatesPayload>(`/api/hub/updates?hub_id=${encodeURIComponent(hubId)}`)
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, [hubId]);

  const recipe = data?.active_recipe;
  const kept = recipe?.kept_count;
  if (error) return null;
  if (!recipe || recipe.attestation !== "LEARNED_STRUCTURAL" || reset) {
    return null;
  }

  async function resetToBase() {
    if (!recipe?.recipe_id) return;
    try {
      await api(`/api/hub/${encodeURIComponent(hubId)}/dream/diff/${encodeURIComponent(recipe.recipe_id)}/revert`, {
        method: "POST",
        body: JSON.stringify({ category: "visual" }),
      });
      setReset(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reset the evolved style.");
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs">
      <Sparkles className="h-3 w-3" />
      <span>
        Evolved Style
        {typeof kept === "number" ? ` · ${kept} kept ${kept === 1 ? "render" : "renders"}` : ""}
        {typeof recipe.version === "number" && recipe.version > 0 ? ` · v${recipe.version}` : ""}
      </span>
      <Button size="sm" variant="ghost" onClick={() => void resetToBase()}>
        Reset to Base
      </Button>
    </div>
  );
}
