"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export type IconButtonTone = "default" | "danger";

const TONE: Record<IconButtonTone, string> = {
  default: "text-muted hover:text-foreground hover:bg-surface-hover",
  danger: "text-muted hover:text-danger hover:bg-danger/10",
};

export interface IconButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "aria-label" | "title"> {
  label: string;
  icon: ReactNode;
  tone?: IconButtonTone;
  size?: "sm" | "md";
  bordered?: boolean;
}

export function IconButton({
  label,
  icon,
  tone = "default",
  size = "sm",
  bordered = false,
  className,
  ...rest
}: IconButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cn(
        "inline-flex items-center justify-center rounded-lg transition-colors duration-200",
        "disabled:opacity-40 disabled:cursor-not-allowed",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-subtle",
        size === "sm" ? "w-7 h-7" : "w-9 h-9",
        bordered && "border border-ghost",
        TONE[tone],
        className,
      )}
      {...rest}
    >
      {icon}
    </button>
  );
}
