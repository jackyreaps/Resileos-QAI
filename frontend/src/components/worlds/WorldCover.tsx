"use client";

import { useEffect, useRef } from "react";

import { coverFor } from "@/lib/worlds";

export function WorldCover({
  recipeId,
  title,
  heights,
  className = "",
}: {
  recipeId: string;
  title: string;
  heights?: number[];
  className?: string;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const recipe = coverFor(recipeId);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const width = canvas.width;
    const height = canvas.height;
    const gradient = ctx.createLinearGradient(0, 0, width, height);
    gradient.addColorStop(0, recipe.colors[0]);
    gradient.addColorStop(0.55, recipe.colors[1]);
    gradient.addColorStop(1, recipe.colors[2]);
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, width, height);

    const samples = heights && heights.length ? heights : [2, 4, 3, 6, 5, 7, 4, 3];
    ctx.beginPath();
    ctx.moveTo(0, height);
    samples.forEach((value, index) => {
      const x = (index / Math.max(1, samples.length - 1)) * width;
      const y = height - 18 - Math.min(48, Math.abs(value) * 3.2);
      ctx.lineTo(x, y);
    });
    ctx.lineTo(width, height);
    ctx.closePath();
    ctx.fillStyle = "rgba(255,255,255,0.18)";
    ctx.fill();

    ctx.fillStyle = "rgba(255,255,255,0.88)";
    ctx.font = "600 16px Inter, sans-serif";
    ctx.fillText(title.slice(0, 28), 14, 28);
    ctx.font = "12px Inter, sans-serif";
    ctx.fillStyle = "rgba(255,255,255,0.7)";
    ctx.fillText(recipe.label, 14, 46);
  }, [heights, recipe, title]);

  return (
    <canvas
      ref={canvasRef}
      width={480}
      height={220}
      className={`h-36 w-full rounded-xl object-cover ${className}`}
      aria-label={`${title} cover`}
    />
  );
}
