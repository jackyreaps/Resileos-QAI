"use client";

export function ParallaxLayer({
  depth,
  children,
  className = "",
}: {
  depth: 0 | 1 | 2;
  children: React.ReactNode;
  className?: string;
}) {
  const shift = depth === 0 ? 20 : depth === 1 ? 40 : 60;
  return (
    <div
      className={`layer-${depth} ${className}`}
      style={{ transform: `translate3d(0, ${shift * 0.08}px, 0)`, ["--parallax" as string]: `${shift}px` }}
    >
      {children}
    </div>
  );
}
