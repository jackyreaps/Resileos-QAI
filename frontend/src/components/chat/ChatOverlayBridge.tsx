"use client";

import { useEffect } from "react";

import { conflictRaised, stateChange } from "@/lib/overlay/bus";

export function ChatOverlayBridge() {
  useEffect(() => {
    const root = document.querySelector("main") || document.body;
    const scan = () => {
      const text = root.textContent || "";
      if (/CONFLICT|Compare Both Sources/i.test(text)) conflictRaised("chat");
      if (/does not know|ABSTAIN/i.test(text)) stateChange("chat", "abstain", "Does not know");
    };
    const observer = new MutationObserver(scan);
    observer.observe(root, { childList: true, subtree: true, characterData: true });
    return () => observer.disconnect();
  }, []);
  return null;
}
