import { WorldCanvas } from "@/components/world/WorldCanvas";

export default async function SoulWorldPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">World</h1>
      <WorldCanvas soulName={decodeURIComponent(id)} />
    </main>
  );
}
