export function Benchmark({ v, k }: { v: string; k: string }) {
  return (
    <>
      <p className="d2 tabular-nums">{v}</p>
      <p className="mt-2.5 micro text-ink-70">{k}</p>
    </>
  );
}
