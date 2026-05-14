"use client";

import type { ButtonHTMLAttributes } from "react";
import { cn } from "./cn";

export interface ChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  active?: boolean;
}

export function Chip({ active = false, className, children, type = "button", ...rest }: ChipProps) {
  return (
    <button
      {...rest}
      type={type}
      aria-pressed={active}
      className={cn(
        "h-9 rounded-[18px] px-4 text-[13px] transition-colors duration-150",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
        active
          ? "bg-surface-hover font-medium text-foreground"
          : "text-muted hover:text-foreground hover:bg-surface-hover/60",
        className,
      )}
    >
      {children}
    </button>
  );
}
