import { Suspense } from "react";

import { ChatOverlayBridge } from "@/components/chat/ChatOverlayBridge";
import { ChatWorkspace } from "@/components/chat/chat-workspace";
import { ChironTrialHudBanner } from "@/components/chiron/ChironTrialHudBanner";

export default function ChatPage() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-muted-foreground">Opening Chat…</div>}>
      <ChironTrialHudBanner surface="chat" />
      <ChatOverlayBridge />
      <ChatWorkspace />
    </Suspense>
  );
}
