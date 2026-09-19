import { cx } from "./Primitives";

// splits are fractions of the content width and must land in a grid gap; they apply at lg only.
// Drawn at z-index -1 so any solid background inside the section covers the lines.
export function SectionRules({ splits = [] }: { splits?: number[] }) {
  return (
    <div className="frame hidden lg:block" aria-hidden>
      <div className="shell h-full">
        <div className="relative h-full">
          <span className="frame-rule" style={{ left: "calc(-1 * var(--rule-out))" }} />
          {splits.map((f) => (
            <span
              key={f}
              className="frame-rule"
              style={{ left: `${f * 100}%` }}
            />
          ))}
          <span className="frame-rule" style={{ right: "calc(-1 * var(--rule-out))" }} />
        </div>
      </div>
    </div>
  );
}

export function Boundary({
  dotted,
  className,
}: {
  dotted?: boolean;
  className?: string;
}) {
  return (
    <div className={cx("shell", className)}>
      <div className={dotted ? "boundary-dotted" : "boundary"} />
    </div>
  );
}
