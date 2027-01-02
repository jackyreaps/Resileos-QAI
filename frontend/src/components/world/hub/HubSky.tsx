"use client";

import { Environment, Sky, Stars } from "@react-three/drei";
import { useEffect, useState, type ComponentType, type ReactNode } from "react";

export function HubSky({
  hour,
  mood,
  tier,
}: {
  hour: number;
  mood: number;
  tier: "flat" | "drei" | "geospatial";
}) {
  const night = hour < 6 || hour > 19;
  const sunY = Math.sin(((hour - 6) / 12) * Math.PI);
  if (tier === "flat") {
    return (
      <>
        <color attach="background" args={[night ? "#0b1220" : "#7dd3fc"]} />
        <ambientLight intensity={night ? 0.3 : 0.6} />
      </>
    );
  }
  return (
    <>
      <Sky sunPosition={[6, Math.max(0.2, sunY * 8), 4]} turbidity={mood > 0.6 ? 8 : 4} rayleigh={night ? 0.2 : 1.2} />
      {night ? <Stars radius={60} depth={30} count={1200} factor={3} fade speed={0.4} /> : null}
      <Environment preset={night ? "night" : "sunset"} />
      <ambientLight intensity={night ? 0.22 : 0.5} />
      <hemisphereLight args={["#fde68a", "#0f172a", night ? 0.2 : 0.45]} />
      <directionalLight position={[6, Math.max(2, sunY * 8), 4]} intensity={night ? 0.35 : 1.15} castShadow />
      {tier === "geospatial" ? <GeospatialSky hour={hour} /> : null}
    </>
  );
}

function GeospatialSky({ hour }: { hour: number }) {
  const [ready, setReady] = useState(false);
  const [SkyBits, setSkyBits] = useState<null | {
    Atmosphere: ComponentType<{ children?: ReactNode; date?: Date }>;
    Sky: ComponentType;
    Clouds: ComponentType;
  }>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([import("@takram/three-atmosphere/r3f"), import("@takram/three-clouds/r3f")])
      .then(([atmosphere, clouds]) => {
        if (cancelled) return;
        setSkyBits({
          Atmosphere: atmosphere.Atmosphere as never,
          Sky: atmosphere.Sky as never,
          Clouds: clouds.Clouds as never,
        });
        setReady(true);
      })
      .catch(() => setReady(false));
    return () => {
      cancelled = true;
    };
  }, []);

  if (!ready || !SkyBits) return null;
  const date = new Date();
  date.setHours(hour, 0, 0, 0);
  const Atmosphere = SkyBits.Atmosphere;
  const GeoSky = SkyBits.Sky;
  const Clouds = SkyBits.Clouds;
  return (
    <Atmosphere date={date}>
      <GeoSky />
      <Clouds />
    </Atmosphere>
  );
}
