import { SoulChronicleRoute } from "@/components/souls/SoulChronicleRoute";
import { soulStaticParams } from "@/lib/soul-id";

export function generateStaticParams() {
  return soulStaticParams();
}

export default async function SoulChroniclePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulChronicleRoute id={id} />;
}
