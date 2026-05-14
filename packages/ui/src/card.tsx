import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export type CardPadding = "none" | "sm" | "md" | "lg";

// One step tighter on phones, where the page margin already takes room from inputs and tables.
const PADDING: Record<CardPadding, string> = {
  none: "",
  sm: "p-3 sm:p-4",
  md: "p-4 sm:p-5",
  lg: "p-4 sm:p-6",
};

export type CardElement = "div" | "section" | "article" | "li";

export function Card({
  as: Element = "div",
  padding = "md",
  className,
  children,
  ...rest
}: {
  as?: CardElement;
  padding?: CardPadding;
  className?: string;
  children: ReactNode;
} & Omit<HTMLAttributes<HTMLElement>, "className" | "children">) {
  return (
    <Element
      className={cn("rounded-xl border border-ghost bg-card", PADDING[padding], className)}
      {...rest}
    >
      {children}
    </Element>
  );
}

export function Panel({
  title,
  hint,
  meta,
  action,
  className,
  children,
}: {
  title: string;
  hint?: string;
  meta?: string;
  action?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Card className={className}>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1 basis-60">
          <h3 className="text-[16px] font-semibold tracking-[-0.01em] text-foreground">{title}</h3>
          {hint ? <p className="mt-1 text-[13px] leading-relaxed text-muted">{hint}</p> : null}
        </div>
        {meta || action ? (
          <div className="flex shrink-0 items-center gap-3">
            {meta ? <p className="text-[13px] tabular-nums text-muted">{meta}</p> : null}
            {action}
          </div>
        ) : null}
      </div>
      {children}
    </Card>
  );
}
