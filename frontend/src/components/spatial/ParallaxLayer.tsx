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
  const shift = depth === 0 ? 8 : depth === 1 ? 16 : 24;
  return (
    <div className={`layer-${depth} ${className}`} style={{ transform: `translate3d(0,0,0)`, ["--parallax" as string]: `${shift}px` }}>
      {children}
    </div>
  );
}
