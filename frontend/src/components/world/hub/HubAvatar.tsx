"use client";

import { Ecctrl, type EcctrlHandle } from "ecctrl";
import { useEffect, useRef } from "react";

import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { Html } from "@react-three/drei";

export function HubAvatar({
  enabled,
  onMove,
}: {
  enabled: boolean;
  onMove?: (pos: [number, number, number]) => void;
}) {
  const ref = useRef<EcctrlHandle>(null);
  const keys = useRef({ forward: false, backward: false, left: false, right: false, jump: false, run: false });
  const stick = useRef({ x: 0, y: 0 });

  useEffect(() => {
    if (!enabled) return;
    function down(event: KeyboardEvent) {
      if (event.key === "w" || event.key === "ArrowUp") keys.current.forward = true;
      if (event.key === "s" || event.key === "ArrowDown") keys.current.backward = true;
      if (event.key === "a" || event.key === "ArrowLeft") keys.current.left = true;
      if (event.key === "d" || event.key === "ArrowRight") keys.current.right = true;
      if (event.key === " ") keys.current.jump = true;
      if (event.key === "Shift") keys.current.run = true;
    }
    function up(event: KeyboardEvent) {
      if (event.key === "w" || event.key === "ArrowUp") keys.current.forward = false;
      if (event.key === "s" || event.key === "ArrowDown") keys.current.backward = false;
      if (event.key === "a" || event.key === "ArrowLeft") keys.current.left = false;
      if (event.key === "d" || event.key === "ArrowRight") keys.current.right = false;
      if (event.key === " ") keys.current.jump = false;
      if (event.key === "Shift") keys.current.run = false;
    }
    function pad(event: Event) {
      const detail = (event as CustomEvent<{ x?: number; y?: number }>).detail;
      stick.current = { x: detail?.x || 0, y: detail?.y || 0 };
    }
    function joy(event: Event) {
      const detail = (event as CustomEvent<{ x?: number; y?: number }>).detail;
      stick.current = { x: detail?.x || 0, y: detail?.y || 0 };
    }
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("resileos:pad", pad);
    window.addEventListener("resileos:stick", joy);
    let frame = 0;
    const tick = () => {
      const input = {
        forward: keys.current.forward || stick.current.y < -0.3,
        backward: keys.current.backward || stick.current.y > 0.3,
        leftward: keys.current.left || stick.current.x < -0.3,
        rightward: keys.current.right || stick.current.x > 0.3,
        jump: keys.current.jump,
        run: keys.current.run,
      };
      ref.current?.setMovement(input);
      const pos = ref.current?.currPos;
      if (pos && onMove) onMove([pos.x, pos.y, pos.z]);
      frame = window.requestAnimationFrame(tick);
    };
    frame = window.requestAnimationFrame(tick);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("resileos:pad", pad);
      window.removeEventListener("resileos:stick", joy);
    };
  }, [enabled, onMove]);

  if (!enabled) return null;
  return (
    <Ecctrl ref={ref} position={[0, 1.2, 2]} capsuleHalfHeight={0.35} capsuleRadius={0.28} maxWalkVel={2.4}>
      <mesh>
        <capsuleGeometry args={[0.28, 0.7, 4, 8]} />
        <meshStandardMaterial color="#d4a359" />
      </mesh>
      <Html position={[0, 1.1, 0]} center>
        <MedallionAvatar state="idle" micLevel={0} size={36} label="Your Soul" />
      </Html>
    </Ecctrl>
  );
}
