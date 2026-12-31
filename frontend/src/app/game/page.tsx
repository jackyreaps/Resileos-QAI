import { PlayWorld } from "@/components/game/PlayWorld";

export default function GamePage() {
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">Play</h1>
      <PlayWorld title="Sample world" />
    </main>
  );
}
