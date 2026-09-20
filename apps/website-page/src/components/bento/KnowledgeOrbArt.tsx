import Image from "next/image";
import { Icon, type IconName } from "./pieces";

type Source = {
  icon: IconName;
  title: string;
  meta: string;
  // Where the line meets the source, as a share of the drawing.
  x: number;
  y: number;
  below?: boolean;
};

const SOURCES: Source[] = [
  {
    icon: "globe",
    title: "Whole website",
    meta: "northbound.example",
    x: 25,
    y: 30,
  },
  {
    icon: "doc",
    title: "Returns policy",
    meta: "PDF · 4 pages",
    x: 75,
    y: 22,
  },
  {
    icon: "note",
    title: "Opening hours",
    meta: "Pasted text",
    x: 24,
    y: 76,
    below: true,
  },
  {
    icon: "store",
    title: "Shopify policies",
    meta: "From your store",
    x: 75,
    y: 70,
    below: true,
  },
];

export function KnowledgeOrbArt() {
  return (
    <div className="relative h-[300px] w-full max-w-[380px]">
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 h-full w-full"
        aria-hidden
      >
        {SOURCES.map((s) => (
          <line
            key={s.title}
            x1="50"
            y1="50"
            x2={s.x}
            y2={s.y}
            stroke="rgba(38,38,38,0.32)"
            strokeWidth="1"
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </svg>

      <div className="absolute top-1/2 left-1/2 h-[100px] w-[100px] -translate-x-1/2 -translate-y-1/2 overflow-hidden rounded-full shadow-[inset_0_0_0_1px_rgba(207,205,238,0.6),0_10px_30px_-12px_rgba(226,131,63,0.45)] sm:h-[116px] sm:w-[116px]">
        <div className="hero-orb-flow">
          <Image
            src="/hero-orb/orb-texture.png"
            alt=""
            fill
            sizes="116px"
            className="scale-110 object-cover"
          />
        </div>
      </div>

      {SOURCES.map((s) => (
        <div key={s.title}>
          <span
            className="absolute h-[7px] w-[7px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-ink-55 shadow-[0_0_0_3px_rgba(255,254,252,0.8)]"
            style={{ left: `${s.x}%`, top: `${s.y}%` }}
          />
          <div
            className="lift-2 absolute flex w-max max-w-[min(184px,48%)] items-center gap-2 rounded-[8px] bg-surface px-2.5 py-2"
            style={{
              left: `${s.x}%`,
              top: `${s.y}%`,
              translate: s.below ? "-50% 10px" : "-50% calc(-100% - 10px)",
            }}
          >
            <span className="grid h-5 w-5 shrink-0 place-items-center rounded-[5px] bg-paper-3 text-ink-70">
              <Icon name={s.icon} />
            </span>
            <span className="min-w-0">
              <span className="block truncate micro text-ink">{s.title}</span>
              <span className="block truncate m3 text-ink-55">{s.meta}</span>
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}
