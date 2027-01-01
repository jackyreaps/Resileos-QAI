"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { useRouter } from "next/navigation";
import { useRef } from "react";
import type { Mesh } from "three";

import { PROJECTS } from "@/lib/spatial/routes";

function Place({
  color,
  position,
  href,
  label,
}: {
  color: string;
  position: [number, number, number];
  href: string;
  label: string;
}) {
  const ref = useRef<Mesh>(null);
  const router = useRouter();
  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.position.y = position[1] + Math.sin(clock.elapsedTime + position[0]) * 0.12;
  });
  return (
    <mesh
      ref={ref}
      position={position}
      onClick={() => router.push(href)}
      onPointerOver={() => {
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={() => {
        document.body.style.cursor = "";
      }}
    >
      <sphereGeometry args={[0.38, 24, 24]} />
      <meshStandardMaterial color={color} roughness={0.3} metalness={0.25} />
      <mesh>
        <sphereGeometry args={[0.42, 16, 16]} />
        <meshBasicMaterial color={color} transparent opacity={0.12} />
      </mesh>
      <mesh visible={false}>
        <boxGeometry />
      </mesh>
      <mesh userData={{ label }} />
    </mesh>
  );
}

export function HeroScene() {
  const places = PROJECTS.slice(0, 6);
  return (
    <div className="h-56 w-full sm:h-72" aria-label="Interactive map of rooms">
      <Canvas camera={{ position: [0, 0.4, 5.2], fov: 42 }} dpr={[1, 1.5]} gl={{ antialias: true, alpha: true }}>
        <ambientLight intensity={0.55} />
        <pointLight position={[3, 2, 4]} intensity={18} />
        <mesh>
          <sphereGeometry args={[1.35, 32, 32]} />
          <meshStandardMaterial color="#1e3a5f" roughness={0.55} metalness={0.15} />
        </mesh>
        {places.map((place, index) => {
          const angle = (index / places.length) * Math.PI * 2;
          return (
            <Place
              key={place.id}
              color={["#7dd3fc", "#c4b5fd", "#f9a8d4", "#34d399", "#fbbf24", "#fb7185"][index]}
              position={[Math.cos(angle) * 2.1, Math.sin(angle * 1.3) * 0.4, Math.sin(angle) * 2.1]}
              href={place.href}
              label={place.name}
            />
          );
        })}
      </Canvas>
    </div>
  );
}
