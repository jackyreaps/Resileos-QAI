import { PlayWorld } from "@/components/game/PlayWorld";

export default async function SoulGamePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">Play</h1>
      <PlayWorld title={decodeURIComponent(id)} />
    </main>
  );
}
