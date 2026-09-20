"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { cx } from "../ui/Primitives";

export function Sequence({
  children,
  className,
  once = true,
}: {
  children: ReactNode;
  className?: string;
  once?: boolean;
}) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [inView, setInView] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const io = new IntersectionObserver(
      (entries) => {
        const visible = entries.some((e) => e.isIntersecting);
        if (visible) {
          setInView(true);
          if (once) io.disconnect();
        } else if (!once) {
          setInView(false);
        }
      },
      { rootMargin: "0px 0px -12% 0px", threshold: 0.25 },
    );
    io.observe(node);
    return () => io.disconnect();
  }, [once]);

  return (
    <div ref={ref} className={cx("seq", inView && "is-in", className)}>
      {children}
    </div>
  );
}
