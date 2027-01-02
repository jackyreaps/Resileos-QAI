"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import type { Mesh } from "three";

function Orb({ color, position, speed }: { color: string; position: [number, number, number]; speed: number }) {
  const ref = useRef<Mesh>(null);
  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.position.y = position[1] + Math.sin(clock.elapsedTime * speed) * 0.18;
    ref.current.rotation.y = clock.elapsedTime * 0.25;
  });
  return (
    <mesh ref={ref} position={position}>
      <icosahedronGeometry args={[0.55, 1]} />
      <meshStandardMaterial color={color} roughness={0.25} metalness={0.35} />
    </mesh>
  );
}

export function HeroScene() {
  const lights = useMemo(() => ({ ambient: 0.55, point: 18 }), []);
  return (
    <div className="h-56 w-full sm:h-72" aria-hidden="true">
      <Canvas camera={{ position: [0, 0, 4.2], fov: 42 }} dpr={[1, 1.5]} gl={{ antialias: true, alpha: true }}>
        <ambientLight intensity={lights.ambient} />
        <pointLight position={[3, 2, 4]} intensity={lights.point} />
        <Orb color="#7dd3fc" position={[-1.3, 0.1, 0]} speed={0.9} />
        <Orb color="#c4b5fd" position={[0.1, -0.15, 0.2]} speed={1.1} />
        <Orb color="#f9a8d4" position={[1.35, 0.2, -0.1]} speed={0.8} />
      </Canvas>
    </div>
  );
}
