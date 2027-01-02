import { SoulHireRoute } from "@/components/souls/SoulHireRoute";
import { soulStaticParams } from "@/lib/soul-id";

export function generateStaticParams() {
  return soulStaticParams();
}

export default async function SoulHirePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulHireRoute id={id} />;
}
