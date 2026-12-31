import { VideoRoom } from "@/components/video/VideoRoom";

export default function VideoPage() {
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-8">
      <h1 className="mb-4 text-2xl font-semibold">Video</h1>
      <VideoRoom />
    </main>
  );
}
