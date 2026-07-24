import type { ReactNode } from "react";
import { cn } from "./cn";

export function EmptyState({
  icon,
  title,
  description,
  action,
  flush = false,
  className,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  flush?: boolean;
  className?: string;
}) {
  return (
    <div className={cn(flush ? "px-6 py-16 text-center" : "rounded-xl border border-ghost bg-surface px-6 py-16 text-center", className)}>
      {icon ? <div className="mb-3 flex justify-center text-muted opacity-60">{icon}</div> : null}
      <p className="text-[13px] font-medium text-foreground">{title}</p>
      {description ? (
        <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-muted">{description}</p>
      ) : null}
      {action ? <div className="mt-5 flex justify-center">{action}</div> : null}
    </div>
  );
}
