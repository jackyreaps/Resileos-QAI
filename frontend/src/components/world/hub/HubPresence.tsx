"use client";

import { Html } from "@react-three/drei";

import type { PresenceMarker } from "@/lib/world/presence";

export function HubPresence({
  markers,
  onFollow,
}: {
  markers: PresenceMarker[];
  onFollow: (marker: PresenceMarker) => void;
}) {
  return (
    <>
      {markers
        .filter((row) => row.kind === "user" || row.kind === "commons")
        .map((marker) => (
          <group key={marker.id} position={[marker.x, 0.7, marker.z]}>
            <mesh
              onClick={(event) => {
                event.stopPropagation();
                if (marker.followable) onFollow(marker);
              }}
            >
              <sphereGeometry args={[0.16, 10, 10]} />
              <meshStandardMaterial color={marker.kind === "commons" ? "#fbbf24" : "#2dd4bf"} emissive="#2dd4bf" emissiveIntensity={0.5} />
            </mesh>
            <Html position={[0, 0.4, 0]} center>
              <button type="button" className="rounded-full bg-slate-950/80 px-2 py-0.5 text-[10px] text-white" onClick={() => marker.followable && onFollow(marker)}>
                {marker.label}
              </button>
            </Html>
          </group>
        ))}
    </>
  );
}
