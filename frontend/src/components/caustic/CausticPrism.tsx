"use client";

import dynamic from "next/dynamic";

import { CAUSTIC_PRISM } from "@/lib/caustic/shaders";

const ShaderCanvas = dynamic(() => import("@/components/caustic/ShaderCanvas").then((mod) => mod.ShaderCanvas), { ssr: false });

export function CausticPrism({ className = "" }: { className?: string }) {
  return <ShaderCanvas fragment={CAUSTIC_PRISM} className={className} />;
}
