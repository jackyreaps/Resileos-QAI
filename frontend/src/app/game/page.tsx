import { PlayWorld } from "@/components/game/PlayWorld";
import { NoiseBackdrop } from "@/components/visual/NoiseBackdrop";
import { SpotlightCard } from "@/components/ui/spotlight-card";

export default function GamePage() {
  return (
    <main className="relative mx-auto w-full max-w-3xl px-4 py-8">
      <NoiseBackdrop className="pointer-events-none absolute inset-0 -z-10 opacity-40" />
      <h1 className="mb-4 text-2xl font-semibold">Play</h1>
      <SpotlightCard>
        <PlayWorld title="Sample world" />
      </SpotlightCard>
    </main>
  );
}
