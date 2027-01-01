"use client";

export function AgentEye({
  blink = false,
  widen = false,
  red = false,
  tone,
}: {
  blink?: boolean;
  widen?: boolean;
  red?: boolean;
  tone?: "green" | "yellow" | "red";
}) {
  const size = widen ? 18 : 12;
  const color =
    tone === "green" ? "#16a34a" : tone === "yellow" ? "#ca8a04" : tone === "red" || red ? "#dc2626" : "#38bdf8";
  return (
    <span
      aria-label="Agent eye"
      className={`inline-block rounded-full ${blink ? "animate-pulse" : ""}`}
      style={{
        width: size,
        height: size,
        background: color,
        boxShadow: color === "#dc2626" ? "0 0 0 3px rgba(220,38,38,0.25)" : "none",
      }}
    />
  );
}
