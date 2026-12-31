"use client";

import { motion } from "motion/react";

import { useSpatial } from "@/lib/spatial/store";

export function ScaleZoom({ level, children }: { level: number; children: React.ReactNode }) {
  const current = useSpatial((state) => state.level);
  const active = current === level;
  return (
    <motion.div
      animate={{
        scale: active ? 1 : 0.8,
        filter: active ? "blur(0px)" : "blur(4px)",
        opacity: active ? 1 : 0.5,
      }}
      transition={{ type: "spring", stiffness: 200, damping: 25 }}
      className="h-full w-full"
    >
      {children}
    </motion.div>
  );
}
