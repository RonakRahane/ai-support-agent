import type { ReactNode } from "react";
import { cn } from "./cn";
import { type Tone, toneText } from "./tone";

export function Stat({
  label,
  value,
  note,
  tone = "neutral",
  className,
  children,
}: {
  label: string;
  value: ReactNode;
  note?: string;
  tone?: Tone;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <div className={cn("rounded-xl border border-ghost bg-card p-4 sm:p-5", className)}>
      <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{label}</p>
      <p className={cn("mt-2.5 sm:mt-4 text-[20px] sm:text-[28px] font-semibold leading-none tracking-[-0.02em] tabular-nums", toneText[tone])}>
        {value}
      </p>
      {note ? <p className="mt-2 sm:mt-3 text-[12px] leading-relaxed text-muted">{note}</p> : null}
      {children}
    </div>
  );
}

export function StatGrid({ columns = 4, className, children }: {
  columns?: 2 | 3 | 4 | 5;
  className?: string;
  children: ReactNode;
}) {
  // While the grid is two wide, an odd last card spans the row instead of leaving a hole.
  const cols = {
    2: "",
    3: "lg:grid-cols-3 lg:[&>:last-child:nth-child(odd)]:col-span-1",
    4: "lg:grid-cols-4 lg:[&>:last-child:nth-child(odd)]:col-span-1",
    5: "lg:grid-cols-5 lg:[&>:last-child:nth-child(odd)]:col-span-1",
  }[columns];
  return (
    <div className={cn("grid grid-cols-2 gap-3 sm:gap-4 [&>:last-child:nth-child(odd)]:col-span-2", cols, className)}>
      {children}
    </div>
  );
}
