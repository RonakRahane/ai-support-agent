import type { CSSProperties, ReactNode } from "react";
import { cx } from "../ui/Primitives";

// s is when a step appears and e when it gives way (see .seq in the stylesheet).
export function at(s: number, e?: number): CSSProperties {
  return {
    ["--s" as string]: s,
    ...(e === undefined ? {} : { ["--e" as string]: e }),
  };
}

export function Surface({
  children,
  className,
  style,
}: {
  children: ReactNode;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      className={cx(
        "lift-2 overflow-hidden rounded-[8px] bg-surface",
        className,
      )}
      style={style}
    >
      {children}
    </div>
  );
}

export function SurfaceHead({
  title,
  right,
  className,
}: {
  title: ReactNode;
  right?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cx(
        "flex items-center justify-between gap-3 border-b border-[color:var(--color-line-soft)] px-4 py-3",
        className,
      )}
    >
      <span className="min-w-0 truncate eyebrow text-ink-40">{title}</span>
      {right}
    </div>
  );
}

const ICON_PATHS = {
  check: <path d="M2.5 6.4 5 8.9l4.6-5.3" />,
  doc: (
    <>
      <path d="M3 1.8h4l2.4 2.4v6.2H3z" />
      <path d="M7 1.8v2.4h2.4" />
    </>
  ),
  store: (
    <>
      <path d="M2.2 4.4h7.6l-.6 6H2.8z" />
      <path d="M4.2 4.4V3.6a1.8 1.8 0 0 1 3.6 0v.8" />
    </>
  ),
  note: (
    <>
      <path d="M2.4 2h7.2v8H2.4z" />
      <path d="M4 4.4h4M4 6.2h4M4 8h2.4" />
    </>
  ),
  link: (
    <>
      <path d="M5 7 7 5" />
      <path d="M5.6 3.4 6.5 2.5a2 2 0 0 1 2.9 2.9l-.9.9M6.4 8.6l-.9.9a2 2 0 0 1-2.9-2.9l.9-.9" />
    </>
  ),
  globe: (
    <>
      <circle cx="6" cy="6" r="4.2" />
      <path d="M1.8 6h8.4M6 1.8c1.4 1.4 1.4 7 0 8.4M6 1.8c-1.4 1.4-1.4 7 0 8.4" />
    </>
  ),
  lock: (
    <>
      <path d="M3 5.4h6v4.6H3z" />
      <path d="M4.2 5.4V4a1.8 1.8 0 0 1 3.6 0v1.4" />
    </>
  ),
  bell: (
    <>
      <path d="M3.2 8.2V5.6a2.8 2.8 0 0 1 5.6 0v2.6l.8.9H2.4z" />
      <path d="M5 10.3a1.1 1.1 0 0 0 2 0" />
    </>
  ),
  person: (
    <>
      <circle cx="6" cy="4.2" r="1.9" />
      <path d="M2.4 10.2a3.6 3.6 0 0 1 7.2 0" />
    </>
  ),
  mic: (
    <>
      <path d="M4.6 2.9a1.4 1.4 0 0 1 2.8 0v2.9a1.4 1.4 0 0 1-2.8 0z" />
      <path d="M3 5.6a3 3 0 0 0 6 0M6 8.6v1.6" />
    </>
  ),
  up: <path d="M6 9.6V2.6M3.2 5.3 6 2.5l2.8 2.8" />,
  upload: <path d="M6 8.2V2.4M3.6 4.6 6 2.2l2.4 2.4M2.4 9.8h7.2" />,
  chevron: <path d="m4.4 3 3 3-3 3" />,
} as const;

export type IconName = keyof typeof ICON_PATHS;

export function Icon({
  name,
  className,
}: {
  name: IconName;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 12 12"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cx("h-3 w-3 shrink-0", className)}
    >
      {ICON_PATHS[name]}
    </svg>
  );
}

export function SourceTag({
  icon,
  children,
  className,
}: {
  icon: IconName;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        "inline-flex max-w-full items-center gap-1.5 rounded-[6px] bg-cite-tint px-2 py-[3px] text-[11.5px] leading-[1.35] text-cite",
        className,
      )}
    >
      <Icon name={icon} className="h-[11px] w-[11px]" />
      <span className="truncate">{children}</span>
    </span>
  );
}

// With tickAt, an empty ring shows first and the tick lands at that point in the sequence.
export function CheckLine({
  children,
  state = "pass",
  tickAt,
  className,
}: {
  children: ReactNode;
  state?: "pass" | "hold";
  tickAt?: number;
  className?: string;
}) {
  const mark = (
    <span
      className={cx(
        "grid h-4 w-4 place-items-center rounded-full",
        state === "pass" ? "bg-pass-tint text-pass" : "bg-hold-tint text-hold",
      )}
    >
      {state === "pass" ? (
        <Icon name="check" className="h-[9px] w-[9px]" />
      ) : (
        <svg viewBox="0 0 10 10" className="h-[7px] w-[7px]" aria-hidden>
          <path
            d="M2 2 8 8M8 2 2 8"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
          />
        </svg>
      )}
    </span>
  );
  return (
    <div className={cx("flex items-center gap-2.5", className)}>
      {tickAt === undefined ? (
        <span className="shrink-0">{mark}</span>
      ) : (
        <span className="seq-stack shrink-0">
          <span className="h-4 w-4 rounded-full ring-1 ring-[color:var(--color-line-strong)] ring-inset" />
          <span className="seq-in" style={at(tickAt)}>
            {mark}
          </span>
        </span>
      )}
      <span className="min-w-0 truncate micro text-ink-70">{children}</span>
    </div>
  );
}

export function Dots({ className }: { className?: string }) {
  return (
    <span className={cx("dots", className)}>
      {[0, 1, 2, 5, 4, 3, 6, 7, 8].map((d, i) => (
        <span key={i} style={{ ["--d" as string]: d }} />
      ))}
    </span>
  );
}

export function CustomerBubble({
  children,
  className,
  style,
}: {
  children: ReactNode;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div className={cx("flex justify-end", className)} style={style}>
      <p className="max-w-[86%] rounded-[14px] rounded-br-[5px] bg-ink px-3.5 py-2.5 text-[13px] leading-[1.45] text-paper">
        {children}
      </p>
    </div>
  );
}

export function ReplyBubble({
  children,
  lifted,
  className,
  style,
}: {
  children: ReactNode;
  lifted?: boolean;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div className={cx("flex justify-start", className)} style={style}>
      <div
        className={cx(
          "max-w-[92%] rounded-[14px] rounded-bl-[5px] px-3.5 py-2.5 text-[13px] leading-[1.5] text-ink",
          lifted
            ? "lift-2 max-w-full bg-surface"
            : "bg-paper-2 shadow-[inset_0_0_0_1px_rgba(38,38,38,0.05)]",
        )}
      >
        {children}
      </div>
    </div>
  );
}

export function StatusLine({
  children,
  working,
  className,
  style,
}: {
  children: ReactNode;
  working?: boolean;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      className={cx("flex items-center gap-2 m2 text-ink-55", className)}
      style={style}
    >
      {working ? (
        <Dots className="text-pass" />
      ) : (
        <span className="text-pass">&gt;</span>
      )}
      <span className="truncate">{children}</span>
    </div>
  );
}

export function Avatar({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        "grid h-6 w-6 shrink-0 place-items-center rounded-full bg-paper-3 m3 text-ink-55",
        className,
      )}
    >
      {children}
    </span>
  );
}
