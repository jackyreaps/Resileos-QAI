import { SoulConversation } from "@/components/souls/SoulConversation";

export default async function SoulTextPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulConversation soulId={decodeURIComponent(id)} forceText />;
}
