import { VideoRoom } from "@/components/video/VideoRoom";

export default async function SoulVideoPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">Soul video</h1>
      <VideoRoom soulName={decodeURIComponent(id)} />
    </main>
  );
}
