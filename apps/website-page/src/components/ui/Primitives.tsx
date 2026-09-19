import type { ReactNode } from "react";

export function cx(...parts: Array<string | false | null | undefined>) {
  return parts.filter(Boolean).join(" ");
}

export function Shell({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={cx("shell", className)}>{children}</div>;
}

export function Label({
  children,
  tone = "ink",
  className,
}: {
  children: ReactNode;
  tone?: "ink" | "light" | "field";
  className?: string;
}) {
  const tones = {
    ink: "text-ink-40",
    light: "text-white/45",
    field: "text-ink/45",
  } as const;
  return <p className={cx("eyebrow", tones[tone], className)}>{children}</p>;
}

export function ModuleHead({
  children,
  meta,
  className,
}: {
  children: ReactNode;
  meta?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cx(
        "flex flex-col gap-2 border-b border-ink pb-3.5",
        "sm:flex-row sm:items-baseline sm:justify-between sm:gap-6",
        className
      )}
    >
      <Label>{children}</Label>
      {meta && <span className="m2 text-ink-28">{meta}</span>}
    </div>
  );
}

export function Marker({ tone = "ink" }: { tone?: "ink" | "light" }) {
  return (
    <span
      aria-hidden
      className={cx("label-mark", tone === "ink" ? "text-ink-55" : "text-white/40")}
    />
  );
}

export function Roll({ children }: { children: ReactNode }) {
  return (
    <span className="roll">
      <span>{children}</span>
      <span aria-hidden>{children}</span>
    </span>
  );
}

type ButtonProps = {
  children: ReactNode;
  href?: string;
  variant?: "ink" | "neutral";
  size?: "sm" | "md";
  className?: string;
};

export function Button({
  children,
  href = "#demo",
  variant = "ink",
  size = "md",
  className,
}: ButtonProps) {
  const sizes = {
    sm: "h-9 px-4",
    md: "h-11 px-6",
  } as const;

  const variants = {
    ink: "bg-ink text-paper hover:bg-[#383838]",
    neutral: "bg-neutral text-ink hover:bg-[#c3c4c0]",
  } as const;

  return (
    <a
      href={href}
      className={cx(
        "inline-flex shrink-0 items-center justify-center rounded-full eyebrow",
        "transition-[background-color] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
        sizes[size],
        variants[variant],
        className
      )}
    >
      <Roll>{children}</Roll>
    </a>
  );
}

export function Status({
  children,
  tone = "neutral",
  dot = true,
}: {
  children: ReactNode;
  tone?: "neutral" | "pass" | "hold" | "cite";
  dot?: boolean;
}) {
  const tones = {
    neutral: "bg-[rgba(38,38,38,0.06)] text-ink-55",
    pass: "bg-pass-tint text-pass",
    hold: "bg-hold-tint text-hold",
    cite: "bg-cite-tint text-cite",
  } as const;
  const dots = {
    neutral: "bg-ink-28",
    pass: "bg-pass",
    hold: "bg-hold",
    cite: "bg-cite",
  } as const;

  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-[4px]",
        "m3 tracking-[0.1em] whitespace-nowrap uppercase",
        tones[tone]
      )}
    >
      {dot && (
        <span className={cx("h-[5px] w-[5px] rounded-full", dots[tone])} />
      )}
      {children}
    </span>
  );
}

export function Rule({ className }: { className?: string }) {
  return <div className={cx("rule", className)} />;
}
