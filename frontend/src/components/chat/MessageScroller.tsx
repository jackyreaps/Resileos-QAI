"use client";

import { useEffect, useRef, useState } from "react";

export function MessageScroller({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [away, setAway] = useState(false);
  const stick = useRef(true);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const onScroll = () => {
      const gap = node.scrollHeight - node.scrollTop - node.clientHeight;
      stick.current = gap < 48;
      setAway(!stick.current);
    };
    node.addEventListener("scroll", onScroll);
    return () => node.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const node = ref.current;
    if (!node || !stick.current) return;
    node.scrollTop = node.scrollHeight;
  });

  return (
    <div className="relative min-h-0 flex-1">
      <div ref={ref} className="h-full space-y-4 overflow-auto p-3 sm:p-4">
        {children}
      </div>
      {away ? (
        <button
          type="button"
          className="absolute bottom-3 left-1/2 -translate-x-1/2 rounded-full bg-primary px-3 py-1 text-xs text-primary-foreground"
          onClick={() => {
            const node = ref.current;
            if (!node) return;
            node.scrollTop = node.scrollHeight;
            stick.current = true;
            setAway(false);
          }}
        >
          Jump to latest
        </button>
      ) : null}
    </div>
  );
}
