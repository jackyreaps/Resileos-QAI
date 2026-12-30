import { RecipeEvolutionBadge } from "@/components/studio/RecipeEvolutionBadge";

export default function StudioPage() {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-3xl font-semibold">Studio</h1>
        <p className="mt-2 text-sm text-muted-foreground">Rearrange panels, inspect the sample graph, and keep each pane isolated if one fails.</p>
      </div>
      <RecipeEvolutionBadge hubId="anon" />
    </header>
  );
}
