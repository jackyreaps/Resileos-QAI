import Link from "next/link";

import { RecipeEvolutionBadge } from "@/components/studio/RecipeEvolutionBadge";

export default function StudioPage() {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-3xl font-semibold">Studio</h1>
        <p className="mt-2 text-sm text-muted-foreground">Rearrange panels, inspect the sample graph, and keep picture layers you like. If one pane fails, the others stay up.</p>
        <p className="mt-3 text-sm">
          <Link href="/studio/cinema" className="text-primary underline-offset-4 hover:underline">
            Open cinema timeline, queue, mix, and preview
          </Link>
        </p>
      </div>
      <RecipeEvolutionBadge hubId="anon" />
    </header>
  );
}
