"use client";

import type { ReactNode } from "react";
import { cn } from "./cn";
import { Button } from "./button";

export function ErrorState({
  title,
  message,
  detail,
  icon,
  onRetry,
  retryLabel = "Try again",
  retrying = false,
  variant = "banner",
  className,
}: {
  title?: string;
  message: string;
  detail?: string;
  icon?: ReactNode;
  onRetry?: () => void;
  retryLabel?: string;
  retrying?: boolean;
  variant?: "banner" | "block";
  className?: string;
}) {
  const body = (
    <div className="min-w-0 flex-1 space-y-1">
      {title ? <p className="font-medium">{title}</p> : null}
      <p className="leading-relaxed">{message}</p>
      {detail ? <p className="opacity-80">{detail}</p> : null}
      {onRetry ? (
        <div className="pt-2">
          <Button variant="danger" size="sm" onClick={onRetry} loading={retrying}>
            {retryLabel}
          </Button>
        </div>
      ) : null}
    </div>
  );

  return (
    <div
      role="alert"
      className={cn(
        "flex items-start gap-2.5 rounded-xl border border-danger/20 bg-danger/5 text-[13px] text-danger",
        variant === "block" ? "px-5 py-10" : "p-3.5",
        className,
      )}
    >
      {icon ? <span className="mt-0.5 shrink-0">{icon}</span> : null}
      {body}
    </div>
  );
}
