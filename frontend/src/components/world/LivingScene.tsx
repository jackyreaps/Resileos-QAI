"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import type { Group, Mesh } from "three";

import { qualityBudget, type QualityPreset } from "@/lib/quality";

export type WorldPlace = {
  id: string;
  label: string;
  x: number;
  z: number;
  color: string;
};

function Island({ place, active, onPick }: { place: WorldPlace; active: boolean; onPick: (id: string) => void }) {
  const ref = useRef<Mesh>(null);
  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.position.y = 0.35 + Math.sin(clock.elapsedTime * 0.8 + place.x) * 0.08;
    ref.current.rotation.y = clock.elapsedTime * 0.15;
  });
  return (
    <group position={[place.x, 0, place.z]}>
      <mesh
        ref={ref}
        onClick={(event) => {
          event.stopPropagation();
          onPick(place.id);
        }}
        onPointerOver={() => {
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          document.body.style.cursor = "";
        }}
      >
        <cylinderGeometry args={[0.85, 1.05, 0.42, 8]} />
        <meshStandardMaterial color={place.color} roughness={0.35} metalness={0.2} emissive={active ? place.color : "#000000"} emissiveIntensity={active ? 0.35 : 0} />
      </mesh>
      <mesh position={[0, 0.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.15, 1.35, 24]} />
        <meshBasicMaterial color={active ? "#f8fafc" : "#64748b"} transparent opacity={0.7} />
      </mesh>
    </group>
  );
}

function Weather({ count }: { count: number }) {
  const ref = useRef<Group>(null);
  const drops = useMemo(
    () => Array.from({ length: count }, (_, index) => [(index * 17) % 18 - 9, 2 + (index % 7), (index * 11) % 18 - 9] as [number, number, number]),
    [count],
  );
  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.children.forEach((child, index) => {
      child.position.y = ((2 + (index % 7) - clock.elapsedTime * 1.4) % 6) - 0.5;
    });
  });
  if (!count) return null;
  return (
    <group ref={ref}>
      {drops.map((position, index) => (
        <mesh key={index} position={position}>
          <sphereGeometry args={[0.035, 6, 6]} />
          <meshBasicMaterial color="#cbd5e1" />
        </mesh>
      ))}
    </group>
  );
}

function CameraRig({ target, reduce }: { target: [number, number, number]; reduce: boolean }) {
  useFrame(({ camera }) => {
    const next = reduce ? 1 : 0.06;
    camera.position.x += (target[0] - camera.position.x) * next;
    camera.position.y += (target[1] - camera.position.y) * next;
    camera.position.z += (target[2] - camera.position.z) * next;
    camera.lookAt(target[0], 0.4, target[2] - 4);
  });
  return null;
}

function Sky({ hour, mood }: { hour: number; mood: number }) {
  const night = hour < 6 || hour > 19;
  const sunY = Math.sin(((hour - 6) / 12) * Math.PI) * 8;
  return (
    <>
      <color attach="background" args={[night ? "#0b1220" : mood > 0.6 ? "#1e3a5f" : "#7dd3fc"]} />
      <fog attach="fog" args={[night ? "#0b1220" : "#93c5fd", 12, 32]} />
      <ambientLight intensity={night ? 0.25 : 0.55} />
      <hemisphereLight args={["#fde68a", "#0f172a", night ? 0.2 : 0.45]} />
      <directionalLight position={[6, Math.max(2, sunY), 4]} intensity={night ? 0.35 : 1.15} castShadow />
      <mesh position={[0, -0.2, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <circleGeometry args={[16, 48]} />
        <meshStandardMaterial color={night ? "#111827" : "#1d4ed8"} roughness={0.9} />
      </mesh>
    </>
  );
}

export function LivingScene({
  places,
  focusId,
  quality,
  hour,
  mood,
  onPick,
}: {
  places: WorldPlace[];
  focusId: string;
  quality: QualityPreset;
  hour: number;
  mood: number;
  onPick: (id: string) => void;
}) {
  const budget = qualityBudget(quality);
  const focus = places.find((row) => row.id === focusId) || places[0];
  const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const target: [number, number, number] = focus ? [focus.x, 3.4, focus.z + 5.2] : [0, 5, 12];
  return (
    <Canvas
      camera={{ position: [0, 6, 14], fov: 46 }}
      dpr={[1, budget.dpr]}
      shadows={budget.shadows}
      gl={{ antialias: quality !== "low", alpha: false }}
      data-testid="living-canvas"
    >
      <Sky hour={hour} mood={mood} />
      <CameraRig target={target} reduce={reduce} />
      <Weather count={budget.weather} />
      {places.map((place) => (
        <Island key={place.id} place={place} active={place.id === focusId} onPick={onPick} />
      ))}
    </Canvas>
  );
}
