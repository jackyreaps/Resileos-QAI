"use client";

import { useEffect, useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

export function ScrollProvider({ children }: { children: React.ReactNode }) {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    gsap.registerPlugin(ScrollTrigger);
    const ctx = gsap.context(() => {
      gsap.fromTo(
        "[data-hero-zoom]",
        { scale: 1, filter: "blur(0px)" },
        {
          scale: 0.92,
          filter: "blur(2px)",
          scrollTrigger: { trigger: "[data-hero-zoom]", start: "top top", end: "bottom top", scrub: true },
        },
      );
      gsap.from("[data-zoom-level]", {
        opacity: 0,
        y: 18,
        stagger: 0.08,
        scrollTrigger: { trigger: "[data-zoom-levels]", start: "top 80%" },
      });
    }, root);
    return () => ctx.revert();
  }, []);

  return <div ref={root}>{children}</div>;
}
