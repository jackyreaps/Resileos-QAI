"use client";

export function LiquidSurface({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`liquid-glass relative overflow-hidden rounded-[1.5rem] border border-white/20 ${className}`}
    >
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-white/25 via-transparent to-sky-200/10" />
      <div className="relative">{children}</div>
    </div>
  );
}
