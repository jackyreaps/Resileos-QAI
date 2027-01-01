export const MOTION = {
  press: { type: "spring" as const, stiffness: 520, damping: 32, mass: 0.6 },
  hover: { type: "spring" as const, stiffness: 280, damping: 24, mass: 0.7 },
  sheet: { type: "spring" as const, stiffness: 220, damping: 28, mass: 0.9 },
  swipe: { type: "spring" as const, stiffness: 340, damping: 30, mass: 0.8 },
};

export const EASE = {
  details: "cubic-bezier(0.22, 1, 0.36, 1)",
  thread: "cubic-bezier(0.32, 0.72, 0, 1)",
};

export function snapByVelocity(delta: number, velocity: number, threshold = 56, flick = 0.45): boolean {
  return Math.abs(delta) > threshold || Math.abs(velocity) > flick;
}
