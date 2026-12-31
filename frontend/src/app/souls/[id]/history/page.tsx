import { SoulHistoryRoute } from "@/components/souls/SoulHistoryRoute";
import { soulStaticParams } from "@/lib/soul-id";

export function generateStaticParams() {
  return soulStaticParams();
}

export default async function SoulHistoryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulHistoryRoute id={id} />;
}
