"use client";

import { Physics, RigidBody } from "@react-three/rapier";

export function HubPhysics({ enabled, children }: { enabled: boolean; children: React.ReactNode }) {
  if (!enabled) return <>{children}</>;
  return (
    <Physics gravity={[0, -9.4, 0]}>
      <RigidBody type="fixed" colliders="cuboid">
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.2, 0]} receiveShadow>
          <circleGeometry args={[16, 48]} />
          <meshStandardMaterial color="#1d4ed8" roughness={0.9} />
        </mesh>
      </RigidBody>
      {children}
    </Physics>
  );
}
