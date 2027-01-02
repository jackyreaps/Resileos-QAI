import { SoulGameRoute } from "@/components/souls/SoulRoute";
import { soulStaticParams } from "@/lib/soul-id";

export function generateStaticParams() {
  return soulStaticParams();
}

export default async function SoulGamePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulGameRoute id={id} />;
}
