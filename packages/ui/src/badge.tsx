import { Children, type ReactNode } from "react";
import { cn } from "./cn";
import { type Tone, toneSurface } from "./tone";

// Capitalises the first letter, so callers can pass words straight from the data.
function sentenceCase(children: ReactNode): ReactNode {
  const parts = Children.toArray(children);
  const first = parts[0];
  if (typeof first !== "string" || first.length === 0) return children;
  return [first.charAt(0).toUpperCase() + first.slice(1), ...parts.slice(1)];
}

export function Badge({
  tone = "neutral",
  icon,
  className,
  children,
}: {
  tone?: Tone;
  icon?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-[2px]",
        "text-[11px] font-medium",
        toneSurface[tone],
        className,
      )}
    >
      {icon}
      {sentenceCase(children)}
    </span>
  );
}
