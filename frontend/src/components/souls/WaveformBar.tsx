"use client";

export function WaveformBar({ active, level }: { active: boolean; level: number }) {
  const bars = 16;
  return (
    <div className="flex h-10 items-end justify-center gap-1" aria-hidden>
      {Array.from({ length: bars }, (_, index) => {
        const wave = active ? 0.25 + Math.abs(Math.sin(index * 0.7 + level * 8)) * (0.35 + level) : 0.18;
        return (
          <span
            key={index}
            className="w-1.5 rounded-full bg-primary/80"
            style={{ height: `${Math.max(8, wave * 40)}px`, opacity: active ? 1 : 0.45 }}
          />
        );
      })}
    </div>
  );
}
