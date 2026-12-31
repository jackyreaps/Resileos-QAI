import { SoulConversation } from "@/components/souls/SoulConversation";

export default async function SoulTalkPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SoulConversation soulId={decodeURIComponent(id)} />;
}
