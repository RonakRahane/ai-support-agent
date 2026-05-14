export function Spinner({
  size = 16,
  className,
  label = "Loading",
}: {
  size?: number;
  className?: string;
  label?: string | null;
}) {
  return (
    <span
      role={label ? "status" : undefined}
      aria-label={label ?? undefined}
      aria-hidden={label ? undefined : true}
      className={["inline-block shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent", className]
        .filter(Boolean)
        .join(" ")}
      style={{ width: size, height: size }}
    />
  );
}

export function Loading({
  label,
  size = 20,
  className,
  pad = "py-16",
}: {
  label?: string;
  size?: number;
  className?: string;
  pad?: string;
}) {
  return (
    <div
      className={["flex items-center justify-center gap-2 text-muted", pad, className]
        .filter(Boolean)
        .join(" ")}
    >
      <Spinner size={size} label={label ?? "Loading"} />
      {label ? <span className="text-[13px]">{label}</span> : null}
    </div>
  );
}
