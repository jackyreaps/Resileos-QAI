"use client";

import dynamic from "next/dynamic";

import { TIDE } from "@/lib/caustic/shaders";

const ShaderCanvas = dynamic(() => import("@/components/caustic/ShaderCanvas").then((mod) => mod.ShaderCanvas), { ssr: false });

export function Tide({ className = "" }: { className?: string }) {
  return <ShaderCanvas fragment={TIDE} className={className} />;
}
