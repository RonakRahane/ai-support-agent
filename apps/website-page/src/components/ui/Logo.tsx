import { cx } from "./Primitives";
import { BRAND } from "../../lib/brand";
import { QLetter } from "./QMark";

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
        "lead font-medium tracking-[-0.03em] whitespace-nowrap",
        tone === "ink" ? "text-ink" : "text-white",
        className
      )}
    >
      <span className="sr-only">{BRAND}</span>
      <span aria-hidden="true">
        <QLetter />
        {BRAND.slice(1)}
      </span>
    </span>
  );
}
