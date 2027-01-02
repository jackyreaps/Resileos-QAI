"use client";

import type { PresenceMarker } from "@/lib/world/presence";

export function HubSocial2D({
  markers,
  onFollow,
}: {
  markers: PresenceMarker[];
  onFollow?: (marker: PresenceMarker) => void;
}) {
  if (!markers.length) return null;
  return (
    <div className="pointer-events-none absolute inset-x-3 bottom-10 flex flex-wrap gap-2" data-testid="hub-presence-2d">
      {markers.slice(0, 8).map((marker) => (
        <button
          key={marker.id}
          type="button"
          className="pointer-events-auto rounded-full border border-white/20 bg-slate-950/70 px-2 py-1 text-[10px] text-white"
          onClick={() => onFollow?.(marker)}
        >
          {marker.label} · {marker.status}
        </button>
      ))}
    </div>
  );
}
