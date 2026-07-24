import { cn } from "./cn";
import { type Tone, toneFill } from "./tone";

export function Meter({
  percent,
  tone = "neutral",
  height = 6,
  className,
  label,
  color,
}: {
  percent: number;
  tone?: Tone;
  height?: number;
  className?: string;
  label?: string;
  color?: string;
}) {
  const value = Math.min(100, Math.max(0, Number.isFinite(percent) ? percent : 0));
  return (
    <div
      role={label ? "progressbar" : undefined}
      aria-label={label}
      aria-valuenow={label ? Math.round(value) : undefined}
      aria-valuemin={label ? 0 : undefined}
      aria-valuemax={label ? 100 : undefined}
      className={cn("overflow-hidden rounded-full bg-ghost", className)}
      style={{ height }}
    >
      <div
        className={cn("h-full rounded-full transition-[width]", color ? undefined : toneFill[tone])}
        style={{ width: `${value}%`, ...(color ? { background: color } : {}) }}
      />
    </div>
  );
}
