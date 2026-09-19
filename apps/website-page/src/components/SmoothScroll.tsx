"use client";

import { useEffect } from "react";

// Lenis is stopped during the intro, or it would scroll the locked page under the panel.

export function SmoothScroll() {
  useEffect(() => {
    const fine = window.matchMedia("(pointer: fine)").matches;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!fine || still) return;

    let lenis: { destroy(): void; stop(): void; start(): void } | null = null;
    let cancelled = false;
    const resume = () => lenis?.start();

    import("lenis").then(({ default: Lenis }) => {
      if (cancelled) return;
      lenis = new Lenis({
        duration: 0.9,
        easing: (t: number) => 1 - Math.pow(1 - t, 3),
        autoRaf: true,
        anchors: false,
      });
      if (document.documentElement.dataset.intro === "playing") {
        lenis.stop();
        window.addEventListener("qwesto:intro-done", resume, { once: true });
      }
    });

    return () => {
      cancelled = true;
      window.removeEventListener("qwesto:intro-done", resume);
      lenis?.destroy();
    };
  }, []);

  return null;
}
