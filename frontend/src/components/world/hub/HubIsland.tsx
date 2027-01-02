"use client";

import { Float, Html, Text } from "@react-three/drei";
import { RigidBody, type RapierRigidBody } from "@react-three/rapier";
import { useRef } from "react";

import { LiveAppWindow, type LiveKind } from "@/components/spatial/LiveAppWindow";
import type { WorldPlace } from "@/components/world/LivingScene";

export function HubIsland({
  place,
  active,
  physics,
  html,
  kind,
  onPick,
}: {
  place: WorldPlace;
  active: boolean;
  physics: boolean;
  html: boolean;
  kind: LiveKind;
  onPick: (id: string) => void;
}) {
  const body = useRef<RapierRigidBody>(null);
  const mesh = (
    <Float speed={1.2} rotationIntensity={0.15} floatIntensity={0.35}>
      <mesh
        onClick={(event) => {
          event.stopPropagation();
          onPick(place.id);
        }}
        onPointerDown={(event) => {
          if (!physics || !body.current) return;
          event.stopPropagation();
          body.current.setBodyType(2, true);
        }}
        onPointerUp={(event) => {
          if (!physics || !body.current) return;
          event.stopPropagation();
          body.current.setBodyType(0, true);
          body.current.applyImpulse({ x: 0.2, y: 1.4, z: 0.1 }, true);
        }}
      >
        <cylinderGeometry args={[0.85, 1.05, 0.42, 8]} />
        <meshStandardMaterial color={place.color} roughness={0.35} metalness={0.2} emissive={active ? place.color : "#000000"} emissiveIntensity={active ? 0.35 : 0} />
      </mesh>
      <Text position={[0, 1.15, 0]} fontSize={0.28} color="#f8fafc" anchorX="center">
        {place.label}
      </Text>
      {html ? (
        <Html position={[0, 1.7, 0]} center distanceFactor={8} style={{ pointerEvents: "auto" }}>
          <div className="w-44">
            <LiveAppWindow kind={kind} title={place.label} detail={active ? "near" : "far"} expanded={active} />
          </div>
        </Html>
      ) : null}
    </Float>
  );

  if (!physics) {
    return <group position={[place.x, 0.4, place.z]}>{mesh}</group>;
  }
  return (
    <RigidBody ref={body} position={[place.x, 0.6, place.z]} colliders="hull" restitution={0.45} friction={0.8}>
      {mesh}
    </RigidBody>
  );
}
