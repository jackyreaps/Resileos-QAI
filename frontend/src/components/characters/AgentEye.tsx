"use client";

export function AgentEye({
  blink = false,
  widen = false,
  red = false,
}: {
  blink?: boolean;
  widen?: boolean;
  red?: boolean;
}) {
  const size = widen ? 18 : 12;
  return (
    <span
      aria-label="Agent eye"
      className={`inline-block rounded-full ${blink ? "animate-pulse" : ""}`}
      style={{
        width: size,
        height: size,
        background: red ? "#dc2626" : "#38bdf8",
        boxShadow: red ? "0 0 0 3px rgba(220,38,38,0.25)" : "none",
      }}
    />
  );
}
