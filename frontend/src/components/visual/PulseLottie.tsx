"use client";

import { Lottie } from "lottie-react";
import { useEffect, useState } from "react";

const PULSE = {
  v: "5.7.4",
  fr: 30,
  ip: 0,
  op: 60,
  w: 64,
  h: 64,
  nm: "pulse",
  ddd: 0,
  assets: [],
  layers: [
    {
      ddd: 0,
      ind: 1,
      ty: 4,
      nm: "ring",
      sr: 1,
      ks: {
        o: { a: 1, k: [{ t: 0, s: [80] }, { t: 60, s: [20] }] },
        r: { a: 0, k: 0 },
        p: { a: 0, k: [32, 32, 0] },
        a: { a: 0, k: [0, 0, 0] },
        s: { a: 1, k: [{ t: 0, s: [70, 70, 100] }, { t: 60, s: [110, 110, 100] }] },
      },
      shapes: [
        {
          ty: "el",
          p: { a: 0, k: [0, 0] },
          s: { a: 0, k: [36, 36] },
        },
        {
          ty: "st",
          c: { a: 0, k: [0.49, 0.71, 0.98, 1] },
          o: { a: 0, k: 100 },
          w: { a: 0, k: 3 },
        },
      ],
    },
  ],
};

export function PulseLottie({ label = "Live" }: { label?: string }) {
  const [play, setPlay] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) return;
    const frame = window.requestAnimationFrame(() => setPlay(true));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  if (!play) {
    return <span className="inline-flex h-6 w-6 rounded-full bg-sky-300/70" aria-hidden="true" />;
  }
  return (
    <span className="inline-flex items-center gap-2" aria-label={label}>
      <Lottie src={PULSE} loop autoplay className="h-6 w-6" />
    </span>
  );
}
