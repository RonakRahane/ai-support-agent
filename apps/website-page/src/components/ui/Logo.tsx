import { cx } from "./Primitives";
import { BRAND } from "../../lib/brand";

export function Logo({
  className,
  tone = "ink",
}: {
  className?: string;
  tone?: "ink" | "light";
}) {
  return (
    <span
      className={cx(
        "lead font-medium tracking-[-0.03em]",
        tone === "ink" ? "text-ink" : "text-white",
        className
      )}
    >
      {BRAND}
    </span>
  );
}
