export function BorderBeam({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`relative overflow-hidden rounded-2xl p-[1px] ${className}`}>
      <div className="pointer-events-none absolute inset-[-40%] animate-[spin_6s_linear_infinite] bg-[conic-gradient(from_90deg,transparent,#2dd4bf,#d4a359,transparent)] opacity-80" />
      <div className="relative rounded-[calc(1rem-1px)] bg-card">{children}</div>
    </div>
  );
}
