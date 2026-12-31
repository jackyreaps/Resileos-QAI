"use client";

import { useEffect, useRef, useState } from "react";

export function PlayWorld({ title }: { title: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [score, setScore] = useState(0);
  const keys = useRef({ left: false, right: false, jump: false });

  useEffect(() => {
    const node = canvas.current;
    if (!node) return;
    const ctx = node.getContext("2d");
    if (!ctx) return;
    let x = 40;
    let y = 180;
    let vy = 0;
    let grounded = true;
    let coins = [
      { x: 120, y: 170, got: false },
      { x: 220, y: 140, got: false },
      { x: 300, y: 170, got: false },
    ];
    let raf = 0;
    const tick = () => {
      const width = node.width;
      const height = node.height;
      if (keys.current.left) x -= 3;
      if (keys.current.right) x += 3;
      if (keys.current.jump && grounded) {
        vy = -8;
        grounded = false;
      }
      vy += 0.4;
      y += vy;
      if (y > height - 36) {
        y = height - 36;
        vy = 0;
        grounded = true;
      }
      x = Math.max(12, Math.min(width - 12, x));
      coins = coins.map((coin) => {
        if (!coin.got && Math.hypot(coin.x - x, coin.y - y) < 18) {
          setScore((value) => value + 1);
          return { ...coin, got: true };
        }
        return coin;
      });
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(0, 0, width, height);
      ctx.fillStyle = "#14532d";
      ctx.fillRect(0, height - 24, width, 24);
      ctx.fillStyle = "#38bdf8";
      ctx.beginPath();
      ctx.arc(x, y, 12, 0, Math.PI * 2);
      ctx.fill();
      coins.forEach((coin) => {
        if (coin.got) return;
        ctx.fillStyle = "#f59e0b";
        ctx.beginPath();
        ctx.arc(coin.x, coin.y, 6, 0, Math.PI * 2);
        ctx.fill();
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    const down = (event: KeyboardEvent) => {
      if (event.key === "ArrowLeft" || event.key === "a") keys.current.left = true;
      if (event.key === "ArrowRight" || event.key === "d") keys.current.right = true;
      if (event.key === " " || event.key === "ArrowUp") keys.current.jump = true;
    };
    const up = (event: KeyboardEvent) => {
      if (event.key === "ArrowLeft" || event.key === "a") keys.current.left = false;
      if (event.key === "ArrowRight" || event.key === "d") keys.current.right = false;
      if (event.key === " " || event.key === "ArrowUp") keys.current.jump = false;
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
    };
  }, []);

  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        {title} runs in this browser. Clay Engine native builds are not installed in this preview, so this is the playable stand-in.
      </p>
      <canvas ref={canvas} width={360} height={220} className="w-full max-w-lg rounded-2xl border border-border" />
      <div className="flex gap-2">
        <button type="button" className="rounded-full border px-3 py-2 text-sm" onPointerDown={() => (keys.current.left = true)} onPointerUp={() => (keys.current.left = false)}>
          Left
        </button>
        <button type="button" className="rounded-full border px-3 py-2 text-sm" onPointerDown={() => (keys.current.jump = true)} onPointerUp={() => (keys.current.jump = false)}>
          Jump
        </button>
        <button type="button" className="rounded-full border px-3 py-2 text-sm" onPointerDown={() => (keys.current.right = true)} onPointerUp={() => (keys.current.right = false)}>
          Right
        </button>
      </div>
      <p className="text-sm">Stars gathered: {score}</p>
    </div>
  );
}
