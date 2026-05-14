export function Skeleton({
  className,
  width,
  height = 12,
  rounded = "rounded-lg",
}: {
  className?: string;
  width?: number | string;
  height?: number | string;
  rounded?: string;
}) {
  return (
    <div
      aria-hidden
      className={["animate-pulse bg-ghost", rounded, className].filter(Boolean).join(" ")}
      style={{ width, height }}
    />
  );
}

export function SkeletonText({ lines = 3, className }: { lines?: number; className?: string }) {
  return (
    <div role="status" aria-label="Loading" className={["space-y-2", className].filter(Boolean).join(" ")}>
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} width={i === lines - 1 ? "60%" : "100%"} />
      ))}
    </div>
  );
}
