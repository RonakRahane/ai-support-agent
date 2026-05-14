"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";
import { Spinner } from "./spinner";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md";

// A disabled primary is drawn as an empty well: a half-faded solid button looks broken on a dark card.
const VARIANT: Record<ButtonVariant, string> = {
  primary:
    "bg-button text-button-text hover:opacity-90 disabled:bg-foreground/[0.07] disabled:text-foreground/35 disabled:hover:opacity-100",
  secondary: "bg-surface text-foreground border border-ghost hover:bg-surface-hover disabled:opacity-50",
  ghost: "text-muted hover:text-foreground hover:bg-surface-hover disabled:opacity-50",
  danger: "text-danger border border-danger/20 hover:bg-danger/10 disabled:opacity-50",
};

const SIZE: Record<ButtonSize, string> = {
  sm: "h-8 gap-1.5 px-2.5 text-[12px]",
  md: "h-9 gap-2 px-3.5 text-[13px]",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
}

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  icon,
  disabled,
  className,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(
        "inline-flex items-center justify-center whitespace-nowrap rounded-lg font-medium transition-colors duration-150",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
        "disabled:cursor-not-allowed",
        VARIANT[variant],
        SIZE[size],
        className,
      )}
    >
      {loading ? <Spinner size={size === "sm" ? 12 : 14} label={null} /> : icon}
      {children}
    </button>
  );
}
