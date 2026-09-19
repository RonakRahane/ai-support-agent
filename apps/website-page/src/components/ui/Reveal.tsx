"use client";

import { useEffect, useRef, useState, type ElementType, type ReactNode } from "react";
import { cx } from "./Primitives";

// Text only: fading a card repaints its gradient and grain on every frame and lags.
export function Reveal({
  children,
  as: Tag = "div",
  delay = 0,
  className,
}: {
  children: ReactNode;
  as?: ElementType;
  delay?: number;
  className?: string;
}) {
  const ref = useRef<HTMLElement | null>(null);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    // Reduced motion: the stylesheet already shows every block, so nothing is revealed.
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setShown(true);
          io.disconnect();
        }
      },
      { rootMargin: "0px 0px -10% 0px", threshold: 0 }
    );
    io.observe(node);
    return () => io.disconnect();
  }, []);

  const step = delay > 0 ? 90 : 0;

  return (
    <Tag
      ref={ref}
      className={cx("reveal", shown && "is-in", className)}
      style={{ animationDelay: `${step}ms`, ["--d" as string]: `${step}ms` }}
    >
      {children}
    </Tag>
  );
}

export function Line({ children, i = 0 }: { children: ReactNode; i?: number }) {
  return (
    <span className="line" style={{ ["--i" as string]: i }}>
      <span>{children}</span>
    </span>
  );
}

export function useScrollStep<T extends HTMLElement>(steps: number) {
  const ref = useRef<T | null>(null);
  const [step, setStep] = useState(0);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;

    let frame = 0;
    const measure = () => {
      frame = 0;
      const rect = node.getBoundingClientRect();
      const total = rect.height - window.innerHeight;
      const p =
        total <= 0
          ? rect.top < window.innerHeight * 0.5
            ? 1
            : 0
          : Math.min(1, Math.max(0, -rect.top / total));
      const next = Math.min(steps, Math.floor(p * (steps + 0.35)));
      setStep(next);
    };
    const onScroll = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(measure);
    };

    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [steps]);

  return { ref, step };
}
