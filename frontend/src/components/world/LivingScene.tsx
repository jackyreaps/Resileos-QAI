"use client";

import { AdaptiveDpr, PerformanceMonitor } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { useMemo, useState } from "react";

import { HubAvatar } from "@/components/world/hub/HubAvatar";
import { HubCamera } from "@/components/world/hub/HubCamera";
import { HubIsland } from "@/components/world/hub/HubIsland";
import { HubParticles } from "@/components/world/hub/HubParticles";
import { HubPhysics } from "@/components/world/hub/HubPhysics";
import { HubPresence } from "@/components/world/hub/HubPresence";
import { HubSky } from "@/components/world/hub/HubSky";
import { HubWanderers } from "@/components/world/hub/HubWanderers";
import type { LiveKind } from "@/components/spatial/LiveAppWindow";
import { qualityBudget, type QualityPreset } from "@/lib/quality";
import { listWorldLayers } from "@/lib/world/worldforge";
import type { PresenceMarker } from "@/lib/world/presence";

export type WorldPlace = {
  id: string;
  label: string;
  x: number;
  z: number;
  color: string;
  kind?: LiveKind;
};

export function LivingScene({
  places,
  focusId,
  quality,
  hour,
  mood,
  onPick,
  markers = [],
  walk = false,
  burst = "",
  follow = null,
  onFollow,
}: {
  places: WorldPlace[];
  focusId: string;
  quality: QualityPreset;
  hour: number;
  mood: number;
  onPick: (id: string) => void;
  markers?: PresenceMarker[];
  walk?: boolean;
  burst?: string;
  follow?: [number, number, number] | null;
  onFollow?: (marker: PresenceMarker) => void;
}) {
  const budget = qualityBudget(quality);
  const focus = places.find((row) => row.id === focusId) || places[0];
  const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const target: [number, number, number] = focus ? [focus.x, 3.4, focus.z] : [0, 5, 12];
  const [dpr, setDpr] = useState(budget.dpr);
  const layers = useMemo(() => listWorldLayers(), []);
  return (
    <Canvas
      camera={{ position: [0, 6, 14], fov: 46 }}
      dpr={[1, dpr]}
      shadows={budget.shadows}
      gl={{ antialias: quality !== "low", alpha: false }}
      data-testid="living-canvas"
    >
      <PerformanceMonitor onDecline={() => setDpr(1)} onIncline={() => setDpr(budget.dpr)} />
      <AdaptiveDpr pixelated />
      <HubSky hour={hour} mood={mood} tier={budget.sky} />
      <HubCamera target={target} follow={follow} reduce={reduce} />
      <HubPhysics enabled={budget.physics}>
        {places.map((place) => (
          <HubIsland
            key={place.id}
            place={place}
            active={place.id === focusId}
            physics={budget.physics}
            html={budget.htmlWindows}
            kind={place.kind || "chat"}
            onPick={onPick}
          />
        ))}
        <HubAvatar enabled={walk && budget.walk} />
      </HubPhysics>
      <HubWanderers places={places} markers={markers} enabled={quality !== "low"} />
      <HubPresence markers={markers} onFollow={onFollow || (() => undefined)} />
      <HubParticles count={budget.particles} burst={burst} />
      {layers.map((layer) => (
        <mesh key={layer.id} position={[layer.x, 0.3, layer.z]}>
          <boxGeometry args={[0.4, 0.4, 0.4]} />
          <meshStandardMaterial color="#94a3b8" />
        </mesh>
      ))}
    </Canvas>
  );
}
