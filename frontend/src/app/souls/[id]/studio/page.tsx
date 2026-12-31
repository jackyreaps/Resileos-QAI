import Link from "next/link";

import { AcademyKonvaLayers } from "@/components/chiron/AcademyKonvaLayers";

export default async function SoulStudioPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const soulId = decodeURIComponent(id);
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-4 px-4 py-8">
      <h1 className="text-2xl font-semibold">Soul studio</h1>
      <p className="text-sm text-muted-foreground">A 2D workspace for this Soul. The full Studio app is still available.</p>
      <AcademyKonvaLayers />
      <Link href="/studio" className="text-sm text-primary underline">
        Open the full Studio
      </Link>
      <Link href={`/souls/${soulId}`} className="text-sm text-primary underline">
        Back to talk
      </Link>
    </main>
  );
}
