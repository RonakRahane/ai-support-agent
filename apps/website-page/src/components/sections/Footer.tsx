import { Roll } from "../ui/Primitives";
import { BRAND } from "../../lib/brand";
import { Q_MARK } from "../ui/QMark";
import { PRIVACY_URL, TERMS_URL } from "../links";
import { SystemStatus } from "../ui/SystemStatus";

const BOX = { x: 0, y: 122, w: 3327, h: 1088 } as const;
const Q_SLOT = { x: 45, top: 302, scale: 728.6 / Q_MARK.w, rest: 773.6 } as const;

const DESKTOP = { micro: 22, leading: 23 };
const MOBILE = { micro: 36, leading: 39 };

const QUERIES = [
  "where is my order",
  "it says delivered but nothing arrived",
  "can I change the shipping address",
  "do you ship to Norway",
  "how long does the warranty run",
  "my card was charged twice",
  "is the charcoal one back in stock",
  "what size am I if I'm normally a 10",
  "cancel order #2481",
  "refund still not showing",
  "can I pay on invoice",
  "is it dishwasher safe",
  "two of the three arrived",
  "when is the pre-order shipping",
  "discount code won't apply",
  "do you do exchanges",
  "is this the 2024 model",
  "can you make an exception this once",
  "am I still covered after the repair",
  "will this interact with my medication",
  "is it safe for a six-month-old",
  "can it arrive before Friday",
  "how do I return something",
  "who pays the return postage",
  "the zip broke after a month",
  "did my payment go through",
  "can I add to an order already placed",
  "what's your policy on worn items",
  "is there a student discount",
  "how do I track it",
  "wrong item in the box",
  "does it come with a charger",
  "can I collect in store",
  "how much is next-day delivery",
  "my parcel is three days late",
  "do you price match",
  "is this authentic",
  "can I speak to a person",
];

function row(seed: number, chars: number) {
  let out = "";
  let i = seed;
  while (out.length < chars) {
    out += QUERIES[i % QUERIES.length] + "   ";
    i += 7 + (i % 3);
  }
  return out;
}

const LINKS: [string, string][] = [
  ["How it works", "/#gate"],
  ["Grounding", "/#evidence"],
  ["Decision traces", "/#traces"],
  ["Pricing", "/pricing"],
  ["Questions", "/#faq"],
  ["Get started", "/#demo"],
];

export function Footer() {
  return (
    <footer className="site-footer" aria-label="Site footer">
      <div className="site-footer-inner">
        <div className="shell flex flex-1 flex-col pt-[calc(var(--nav-h)+40px)] pb-8 md:pt-[calc(var(--nav-h)+56px)] md:pb-10">
          <div className="flex flex-col gap-10 md:flex-row md:items-start md:justify-between">
            <nav
              aria-label="Footer"
              className="grid grid-cols-2 gap-x-10 gap-y-4 sm:flex sm:flex-wrap sm:gap-x-9"
            >
              {LINKS.map(([label, href]) => (
                <a key={label} href={href} className="panel-link eyebrow">
                  <Roll>{label}</Roll>
                </a>
              ))}
            </nav>
          </div>

          <div className="flex flex-1 items-center justify-center py-16 md:py-20">
            <div className="w-full sm:w-[72%] sm:max-w-[760px]">
              <QueryMark {...DESKTOP} className="hidden sm:block" />
              <QueryMark {...MOBILE} className="sm:hidden" />
            </div>
          </div>

          <div className="panel-rule" />
          <div className="flex flex-col gap-4 pt-6 sm:grid sm:grid-cols-3 sm:items-center">
            <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2">
              <p className="panel-note eyebrow">© 2026 {BRAND}</p>
              <a href={TERMS_URL} className="panel-link eyebrow">
                <Roll>Terms</Roll>
              </a>
              <a href={PRIVACY_URL} className="panel-link eyebrow">
                <Roll>Privacy</Roll>
              </a>
            </div>
            <div className="flex sm:justify-center">
              <SystemStatus />
            </div>
            <div className="flex flex-wrap items-baseline justify-between gap-6 sm:justify-end">
              <p className="panel-note eyebrow hidden lg:block">
                Product panels are examples
              </p>
              <a
                href="#top"
                className="panel-link eyebrow inline-flex items-center gap-3 sm:justify-self-end"
              >
                <Roll>Back to top</Roll>
                <span aria-hidden>↑</span>
              </a>
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
}

function QueryMark({
  micro,
  leading,
  className,
}: {
  micro: number;
  leading: number;
  className?: string;
}) {
  const chars = Math.ceil((BOX.w / (micro * 0.4365)) * 1.2);
  const rows = Math.ceil(BOX.h / leading) + 1;

  return (
    <div className={className} aria-hidden>
      <svg
        viewBox={`${BOX.x} ${BOX.y} ${BOX.w} ${BOX.h}`}
        className="block w-full"
        role="presentation"
      >
        <defs>
          <mask
            id={`qwesto-queries-${micro}`}
            maskUnits="userSpaceOnUse"
            x={BOX.x}
            y={BOX.y}
            width={BOX.w}
            height={BOX.h}
          >
            <path
              transform={`translate(${Q_SLOT.x} ${Q_SLOT.top}) scale(${Q_SLOT.scale})`}
              d={Q_MARK.d}
              fill="#fff"
            />
            <text
              x={Q_SLOT.rest}
              y="1000"
              fontFamily="Archivo, sans-serif"
              fontSize="1000"
              fontWeight="600"
              letterSpacing="-45"
              fill="#fff"
            >
              {BRAND.slice(1)}
            </text>
          </mask>
        </defs>

        <g mask={`url(#qwesto-queries-${micro})`} fill="var(--color-panel-ink)" opacity="1">
          {Array.from({ length: rows }, (_, i) => (
            <text
              key={i}
              x={-((i * 37) % 260) * (micro / DESKTOP.micro)}
              y={BOX.y + micro * 0.72 + i * leading}
              fontFamily="Archivo, sans-serif"
              fontSize={micro}
              fontWeight="400"
            >
              {row(i * 5 + 1, chars)}
            </text>
          ))}
        </g>
      </svg>
    </div>
  );
}
