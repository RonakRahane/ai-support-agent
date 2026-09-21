import Image from "next/image";

import { Button, cx } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Boundary, SectionRules } from "../ui/Grid";
import { SIGN_UP_URL } from "../links";
import { HeroOrb } from "./HeroOrb";

// Top values are measured off the rendered arc (heroTop in the taller hero frame); re-measure if --orb-cap changes.
// Bubbles must sit clear of the halo, or the page-coloured tail notch shows as a bite.
const BUBBLES = [
  {
    side: "left" as const,
    at: "7%",
    top: "14.5%",
    heroTop: "16.6%",
    per: "8.5s",
    lag: "0s",
    rise: "-9px",
    tail: "left" as const,
    text: "Where is order #1001?",
  },
  {
    side: "right" as const,
    at: "8%",
    top: "13.2%",
    heroTop: "15.6%",
    per: "9.5s",
    lag: "0.9s",
    rise: "-7px",
    tail: "right" as const,
    text: "Can I still return this?",
  },
];

export function Cta({ orb = "sphere" }: { orb?: "sphere" | "hero" }) {
  const hero = orb === "hero";
  return (
    <section id="demo" className="relative isolate section-open-t pb-0">
      <Boundary className="mb-[var(--gap-block)]" />
      <SectionRules />

      <div className="shell">
        <div className="relative isolate">
          <Reveal className="relative z-[5] text-center">
            <p className="eyebrow text-ink-40">Try it on your own website</p>
            <h2 className="d0 mx-auto mt-7">
              <Line>Watch it refuse to</Line>
              <Line i={1}>
                <span className="quiet">answer something.</span>
              </Line>
            </h2>
            <p className="mx-auto mt-8 max-w-[50ch] lead text-ink-70">
              Add your website or a few files, then ask the question your help
              page can&rsquo;t answer. Instead of guessing, it will say so — and
              hand the chat to you.
            </p>

            <div className="mx-auto mt-11 flex w-full max-w-[560px] items-center gap-2 rounded-full bg-surface py-2 pr-2 pl-5 shadow-[0_1px_2px_rgba(38,38,38,0.05),0_18px_44px_-26px_rgba(38,38,38,0.4),0_0_0_1px_rgba(38,38,38,0.08)]">
              <svg
                aria-hidden
                viewBox="0 0 16 16"
                className="h-[15px] w-[15px] shrink-0 text-ink-28"
              >
                <circle
                  cx="7"
                  cy="7"
                  r="4.6"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.6"
                />
                <path
                  d="M10.4 10.4 14 14"
                  stroke="currentColor"
                  strokeWidth="1.6"
                  strokeLinecap="round"
                />
              </svg>
              <span className="min-w-0 flex-1 truncate text-left copy text-ink-40">
                Ask it the question you think it will get wrong
              </span>
              <Button href={SIGN_UP_URL} size="sm">
                Start for free
              </Button>
            </div>

            <p className="mt-7 eyebrow text-ink-40">
              Free plan · 75 credits every month
            </p>
          </Reveal>

          <div
            className={cx("orb-frame orb-gap z-[1]", hero && "orb-frame-hero")}
          >
            {hero ? <HeroOrb /> : <Orb />}

            {BUBBLES.map((b) => (
              <div
                key={b.text}
                className="bubble-float absolute z-[5] hidden sm:block"
                style={{
                  [b.side]: b.at,
                  top: hero ? b.heroTop : b.top,
                  ["--per" as string]: b.per,
                  ["--lag" as string]: b.lag,
                  ["--rise" as string]: b.rise,
                }}
              >
                <Bubble tail={b.tail}>{b.text}</Bubble>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

function Orb({ rotate = -14, zoom = 1.38 }: { rotate?: number; zoom?: number }) {
  return (
    <div
      className="orb-stage"
      style={{
        ["--orb-rotate" as string]: `${rotate}deg`,
        ["--orb-zoom" as string]: zoom,
      }}
      aria-hidden
    >
      <span className="orb-glow" />
      <div className="orb-sphere">
        <Image
          src="/2.png"
          alt=""
          fill
          sizes="120vw"
          className="object-cover"
          priority={false}
        />
      </div>
      <span className="orb-edge" />
      <div className="orb-bloom">
        <Image
          src="/orb/orb-bloom.png"
          alt=""
          fill
          sizes="120vw"
          className="object-cover"
        />
      </div>
    </div>
  );
}

function Bubble({
  children,
  tail,
}: {
  children: React.ReactNode;
  tail: "left" | "right";
}) {
  return (
    <span
      className={cx(
        "bubble small text-ink",
        tail === "left" ? "bubble-l" : "bubble-r"
      )}
    >
      <Image
        src="/orb/orb-bead.png"
        alt=""
        width={14}
        height={14}
        className="chip-bead"
      />
      {children}
    </span>
  );
}
