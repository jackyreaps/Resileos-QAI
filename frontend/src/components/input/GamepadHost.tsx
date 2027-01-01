"use client";

import { useEffect } from "react";

import { readGamepad } from "@/lib/input/gamepad";

export function GamepadHost() {
  useEffect(() => {
    let raf = 0;
    const tick = () => {
      const frame = readGamepad();
      if (frame.actions.length || frame.x || frame.y) {
        window.dispatchEvent(new CustomEvent("resileos:pad", { detail: frame }));
      }
      if (frame.actions.includes("search") || frame.actions.includes("menu")) {
        window.dispatchEvent(new CustomEvent("resileos:cmdk"));
      }
      if (frame.actions.includes("back")) {
        window.history.back();
      }
      raf = window.requestAnimationFrame(tick);
    };
    raf = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(raf);
  }, []);
  return null;
}
