import { SoulProfileRoute } from "@/components/souls/SoulProfileRoute";
import { soulStaticParams } from "@/lib/soul-id";

export function generateStaticParams() {
  return soulStaticParams();
}

export default async function SoulProfilePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulProfileRoute id={id} />;
}
