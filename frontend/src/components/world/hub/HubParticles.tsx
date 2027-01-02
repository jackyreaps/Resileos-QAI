"use client";

import { useFrame } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import { MeshBasicMaterial, type Group } from "three";

export function HubParticles({ count, burst }: { count: number; burst: string }) {
  const batch = useRef<{ update: (delta: number) => void } | null>(null);
  const group = useRef<Group>(null);

  useEffect(() => {
    if (!count) return;
    let disposed = false;
    void import("three.quarks").then((quarks) => {
      if (disposed || !group.current) return;
      const renderer = new quarks.BatchedRenderer();
      const system = new quarks.ParticleSystem({
        duration: 1.2,
        looping: false,
        startLife: new quarks.IntervalValue(0.4, 1.1),
        startSpeed: new quarks.IntervalValue(1.2, 3.4),
        startSize: new quarks.IntervalValue(0.04, 0.12),
        startColor: new quarks.ConstantColor(new quarks.Vector4(0.18, 0.83, 0.75, 1)),
        emissionOverTime: new quarks.IntervalValue(0, 0),
        emissionBursts: [{ time: 0, count: new quarks.IntervalValue(Math.min(count, 48), Math.min(count, 48)), cycle: 1, interval: 0.01, probability: 1 }],
        shape: new quarks.SphereEmitter({ radius: 0.2, thickness: 1 }),
        material: new MeshBasicMaterial({ color: "#2dd4bf", transparent: true }),
        renderMode: quarks.RenderMode.BillBoard,
      });
      renderer.addSystem(system);
      group.current.add(renderer);
      group.current.add(system.emitter);
      system.restart();
      batch.current = renderer;
    }).catch(() => {
      batch.current = null;
    });
    return () => {
      disposed = true;
    };
  }, [count, burst]);

  useFrame((_, delta) => {
    batch.current?.update(delta);
  });

  if (!count) return null;
  return <group ref={group} position={[0, 1.2, 0]} />;
}
