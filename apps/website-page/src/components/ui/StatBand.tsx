import { Children, type ReactNode } from "react";
import { cx } from "./Primitives";

type Columns = 3 | 4;

const GRID: Record<Columns, string> = {
  3: "sm:grid-cols-3",
  4: "sm:grid-cols-2 lg:grid-cols-4",
};

// Where each cell shows its left (v) and top (h) dividers, and its gap from the cell before.
function edges(columns: Columns, i: number) {
  if (i === 0) return { v: "hidden", h: "hidden", pad: "" };
  if (columns === 3 || i === 1) return { v: "hidden sm:block", h: "sm:hidden", pad: "sm:pl-8" };
  if (i === 2) return { v: "hidden lg:block", h: "lg:hidden", pad: "lg:pl-8" };
  return { v: "hidden sm:block", h: "lg:hidden", pad: "sm:pl-8" };
}

export function StatBand({
  columns,
  className,
  children,
}: {
  columns: Columns;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={className}>
      <div className="rule-dots" aria-hidden />
      <div className={cx("grid grid-cols-1", GRID[columns])}>
        {Children.toArray(children).map((child, i) => {
          const edge = edges(columns, i);
          return (
            <div key={i} className={cx("relative py-7 pr-8 md:py-8", edge.pad)}>
              <span aria-hidden className={cx("absolute inset-x-0 top-0 rule-dots", edge.h)} />
              <span aria-hidden className={cx("absolute inset-y-0 left-0 rule-dots-y", edge.v)} />
              {child}
            </div>
          );
        })}
      </div>
      <div className="rule-dots" aria-hidden />
    </div>
  );
}
