"use client";

import { Html } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Group } from "three";

import type { WorldPlace } from "@/components/world/LivingScene";
import type { PresenceMarker } from "@/lib/world/presence";

export function HubWanderers({
  places,
  markers,
  enabled,
}: {
  places: WorldPlace[];
  markers: PresenceMarker[];
  enabled: boolean;
}) {
  const souls = markers.filter((row) => row.kind === "soul" || row.kind === "party");
  const [paths, setPaths] = useState<Record<string, Array<{ x: number; z: number }>>>({});

  useEffect(() => {
    if (!enabled || !souls.length) return;
    let cancelled = false;
    void (async () => {
      try {
        const recast = await import("recast-navigation");
        const generators = await import("recast-navigation/generators");
        await recast.init();
        const positions = [-16, 0, -16, 16, 0, -16, 16, 0, 16, -16, 0, 16];
        const indices = [0, 1, 2, 0, 2, 3];
        const mesh = generators.generateSoloNavMesh(positions, indices, { cs: 0.4, ch: 0.2, walkableRadius: 1 });
        if (!mesh.success || cancelled) return;
        const query = new recast.NavMeshQuery(mesh.navMesh);
        const next: Record<string, Array<{ x: number; z: number }>> = {};
        souls.forEach((soul, index) => {
          const dest = places[index % Math.max(places.length, 1)];
          if (!dest) return;
          const path = query.computePath({ x: soul.x, y: 0, z: soul.z }, { x: dest.x, y: 0, z: dest.z });
          next[soul.id] = (path.path || []).map((point: { x: number; z: number }) => ({ x: point.x, z: point.z }));
        });
        if (!cancelled) setPaths(next);
      } catch {
        /* 2D lerp fallback below */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [enabled, places, souls]);

  if (!enabled) return null;
  return (
    <>
      {souls.map((soul, index) => (
        <Wanderer key={soul.id} marker={soul} path={paths[soul.id]} fallback={places[index % Math.max(places.length, 1)]} />
      ))}
    </>
  );
}

function Wanderer({
  marker,
  path,
  fallback,
}: {
  marker: PresenceMarker;
  path?: Array<{ x: number; z: number }>;
  fallback?: WorldPlace;
}) {
  const ref = useRef<Group>(null);
  const step = useRef(0);
  const dest = useMemo(() => path?.[path.length - 1] || (fallback ? { x: fallback.x, z: fallback.z } : { x: marker.x, z: marker.z }), [path, fallback, marker.x, marker.z]);
  useFrame((_, delta) => {
    if (!ref.current) return;
    const points = path && path.length ? path : [dest];
    const target = points[Math.min(step.current, points.length - 1)];
    const dx = target.x - ref.current.position.x;
    const dz = target.z - ref.current.position.z;
    const dist = Math.hypot(dx, dz);
    if (dist < 0.15 && step.current < points.length - 1) step.current += 1;
    if (dist > 0.02) {
      ref.current.position.x += (dx / dist) * delta * 1.1;
      ref.current.position.z += (dz / dist) * delta * 1.1;
    }
  });
  return (
    <group ref={ref} position={[marker.x, 0.45, marker.z]}>
      <mesh>
        <sphereGeometry args={[0.22, 12, 12]} />
        <meshStandardMaterial color={marker.kind === "party" ? "#f472b6" : "#38bdf8"} emissive="#38bdf8" emissiveIntensity={0.35} />
      </mesh>
      <Html position={[0, 0.5, 0]} center>
        <div className="rounded-full bg-slate-950/80 px-2 py-0.5 text-[10px] text-white">
          {marker.label} · {marker.status}
        </div>
      </Html>
    </group>
  );
}
