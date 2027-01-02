"use client";

import { CameraControls } from "@react-three/drei";
import { useEffect, useRef } from "react";
import type { CameraControls as CameraControlsImpl } from "@react-three/drei";

export function HubCamera({
  target,
  follow,
  reduce,
}: {
  target: [number, number, number];
  follow?: [number, number, number] | null;
  reduce: boolean;
}) {
  const ref = useRef<CameraControlsImpl>(null);
  useEffect(() => {
    const controls = ref.current;
    if (!controls) return;
    const look = follow || target;
    void controls.setLookAt(look[0], look[1] + 3.2, look[2] + 5.4, look[0], 0.4, look[2], !reduce);
  }, [target, follow, reduce]);
  return <CameraControls ref={ref} makeDefault maxDistance={28} minDistance={3} />;
}
