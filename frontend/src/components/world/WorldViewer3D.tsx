"use client";

import { Canvas } from "@react-three/fiber";

const PLACES = [
  { id: "gate", position: [-1.4, 0, 0.4] as [number, number, number], color: "#38bdf8" },
  { id: "path", position: [0, 0.2, 0] as [number, number, number], color: "#a78bfa" },
  { id: "well", position: [1.3, 0, 0.2] as [number, number, number], color: "#f59e0b" },
  { id: "tree", position: [1.8, 0.4, -0.8] as [number, number, number], color: "#34d399" },
];

export function WorldViewer3D() {
  return (
    <div className="h-72 overflow-hidden rounded-3xl border border-border bg-[#0f172a]">
      <Canvas camera={{ position: [0, 1.6, 4.2], fov: 42 }} dpr={[1, 1.25]}>
        <ambientLight intensity={0.6} />
        <directionalLight position={[3, 4, 2]} intensity={1} />
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.4, 0]}>
          <circleGeometry args={[4, 32]} />
          <meshStandardMaterial color="#14532d" />
        </mesh>
        {PLACES.map((place) => (
          <mesh key={place.id} position={place.position}>
            <sphereGeometry args={[0.28, 16, 16]} />
            <meshStandardMaterial color={place.color} />
          </mesh>
        ))}
      </Canvas>
    </div>
  );
}
