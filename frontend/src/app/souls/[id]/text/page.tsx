import { SoulTalkRoute } from "@/components/souls/SoulRoute";
import { soulStaticParams } from "@/lib/soul-id";

export function generateStaticParams() {
  return soulStaticParams();
}

export default async function SoulTextPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulTalkRoute id={id} forceText />;
}
