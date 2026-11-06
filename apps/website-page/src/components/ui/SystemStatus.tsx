import { cx, Roll } from "./Primitives";

export function SystemStatus({ className }: { className?: string }) {
  const statusEnv = (
    process.env.NEXT_PUBLIC_SYSTEM_STATUS ||
    (process.env.NEXT_PUBLIC_SYSTEM_ACTIVE !== undefined
      ? process.env.NEXT_PUBLIC_SYSTEM_ACTIVE === "false" ||
        process.env.NEXT_PUBLIC_SYSTEM_ACTIVE === "0"
        ? "down"
        : "active"
      : "active")
  )
    .toLowerCase()
    .trim();

  const isDown =
    statusEnv === "down" ||
    statusEnv === "degraded" ||
    statusEnv === "outage" ||
    statusEnv === "false" ||
    statusEnv === "0";
  const isActive = !isDown;

  const statusUrl =
    process.env.NEXT_PUBLIC_STATUS_URL ||
    process.env.NEXT_PUBLIC_STATUS_PAGE_URL ||
    process.env.NEXT_PUBLIC_BETTERSTACK_URL ||
    "";

  const label = isActive ? "All systems active" : "System down";

  const badge = (
    <span
      className={cx(
        "inline-flex items-center gap-2 rounded-full border border-[var(--color-panel-line)] px-2.5 py-1",
        "bg-[rgba(233,234,229,0.03)] hover:bg-[rgba(233,234,229,0.08)] transition-colors duration-200",
        "panel-link text-[11px] tracking-wider text-[var(--color-panel-ink)]",
        className
      )}
      title={
        statusUrl
          ? `Status: ${label} (view status page)`
          : `Status: ${label}`
      }
    >
      <span
        className={isActive ? "signal signal-blink" : "signal-down"}
        aria-hidden="true"
      />
      <span className="eyebrow text-[var(--color-panel-ink)]">
        <Roll>{label}</Roll>
      </span>
    </span>
  );

  if (statusUrl) {
    return (
      <a
        href={statusUrl}
        target={statusUrl.startsWith("http") ? "_blank" : undefined}
        rel={statusUrl.startsWith("http") ? "noopener noreferrer" : undefined}
        className="inline-flex focus:outline-none focus-visible:ring-1 focus-visible:ring-ink"
        aria-label={`${label} — view BetterStack status page`}
      >
        {badge}
      </a>
    );
  }

  return badge;
}
