export function GoldenSpiral({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 120" className={className} aria-hidden>
      <path
        d="M60 60 m0 -8 a8 8 0 1 1 -8 8 a16 16 0 1 1 16 -16 a26 26 0 1 1 -26 26 a40 40 0 1 1 40 -40"
        fill="none"
        stroke="#d4a359"
        strokeWidth="2"
      />
    </svg>
  );
}
