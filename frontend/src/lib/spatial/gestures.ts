import { snapByVelocity } from "@/lib/motion";

export type GestureHandlers = {
  onZoom: (dir: "in" | "out") => void;
  onSwipe: (dir: "left" | "right" | "down") => void;
  onDoubleTap?: () => void;
};

function distance(a: Touch, b: Touch): number {
  const dx = a.clientX - b.clientX;
  const dy = a.clientY - b.clientY;
  return Math.hypot(dx, dy);
}

export function bindSpatialGestures(target: HTMLElement, handlers: GestureHandlers): () => void {
  let pinchStart = 0;
  let pinchArmed = false;
  let startX = 0;
  let startY = 0;
  let startT = 0;
  let lastTap = 0;
  let tracking = false;

  const onTouchStart = (event: TouchEvent) => {
    if (event.touches.length === 2) {
      pinchStart = distance(event.touches[0], event.touches[1]);
      pinchArmed = true;
      tracking = false;
      return;
    }
    if (event.touches.length === 1) {
      startX = event.touches[0].clientX;
      startY = event.touches[0].clientY;
      startT = Date.now();
      tracking = true;
    }
  };

  const onTouchMove = (event: TouchEvent) => {
    if (pinchArmed && event.touches.length === 2) {
      const next = distance(event.touches[0], event.touches[1]);
      const delta = next - pinchStart;
      if (Math.abs(delta) > 48) {
        handlers.onZoom(delta > 0 ? "in" : "out");
        pinchArmed = false;
      }
    }
  };

  const onTouchEnd = (event: TouchEvent) => {
    if (pinchArmed) {
      pinchArmed = false;
      return;
    }
    if (!tracking || event.changedTouches.length !== 1) return;
    tracking = false;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - startX;
    const dy = touch.clientY - startY;
    const now = Date.now();
    if (Math.abs(dx) < 12 && Math.abs(dy) < 12) {
      if (now - lastTap < 280) handlers.onDoubleTap?.();
      lastTap = now;
      return;
    }
    const velocity = dx / Math.max(16, Date.now() - startT);
    if (snapByVelocity(dx, velocity) && Math.abs(dx) > Math.abs(dy)) {
      handlers.onSwipe(dx < 0 ? "left" : "right");
      return;
    }
    if (dy > 72 && Math.abs(dy) > Math.abs(dx) && target.scrollTop <= 0) {
      handlers.onSwipe("down");
    }
  };

  target.addEventListener("touchstart", onTouchStart, { passive: true });
  target.addEventListener("touchmove", onTouchMove, { passive: true });
  target.addEventListener("touchend", onTouchEnd, { passive: true });
  return () => {
    target.removeEventListener("touchstart", onTouchStart);
    target.removeEventListener("touchmove", onTouchMove);
    target.removeEventListener("touchend", onTouchEnd);
  };
}

export function pinchDirection(prev: number, next: number): "in" | "out" | null {
  const delta = next - prev;
  if (Math.abs(delta) < 48) return null;
  return delta > 0 ? "in" : "out";
}
