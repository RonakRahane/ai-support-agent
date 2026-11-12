import Image from "next/image";

import { Button, cx } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Boundary, SectionRules } from "../ui/Grid";
import { SIGN_UP_URL } from "../links";
import { HeroOrb } from "./HeroOrb";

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
              Free plan · 50 credits every month
            </p>
          </Reveal>

          <div className="pointer-events-none relative z-[6] mx-auto hidden sm:flex w-full max-w-[940px] items-end justify-between px-4 sm:px-6 md:px-8 pt-8 -mb-4 sm:-mb-6 md:-mb-8">
            <div
              className="bubble-float pointer-events-auto"
              style={{
                ["--per" as string]: "8.5s",
                ["--lag" as string]: "0s",
                ["--rise" as string]: "-9px",
              }}
            >
              <Bubble tail="left">Where is order #1001?</Bubble>
            </div>
            <div
              className="bubble-float pointer-events-auto"
              style={{
                ["--per" as string]: "9.5s",
                ["--lag" as string]: "0.9s",
                ["--rise" as string]: "-5px",
              }}
            >
              <Bubble tail="right">Can I still return this?</Bubble>
            </div>
          </div>

          <div
            className={cx("orb-frame z-[1]", hero && "orb-frame-hero")}
          >
            {hero ? <HeroOrb /> : <Orb />}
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

function BubbleTail({ side }: { side: "left" | "right" }) {
  if (side === "left") {
    // Tail on the right side of the left bubble, pointing right toward center
    return (
      <svg
        aria-hidden="true"
        viewBox="0 0 12 14"
        className="pointer-events-none absolute -right-[8px] bottom-0 h-[14px] w-[12px]"
      >
        <path
          d="M0 0 C1 5, 5 11, 11 14 C6 14, 2 14, 0 12 Z"
          fill="#fbfbf9"
        />
      </svg>
    );
  }
  // Tail on the left side of the right bubble, pointing left toward center
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 12 14"
      className="pointer-events-none absolute -left-[8px] bottom-0 h-[14px] w-[12px]"
    >
      <path
        d="M12 0 C11 5, 7 11, 1 14 C6 14, 10 14, 12 12 Z"
        fill="#fbfbf9"
      />
    </svg>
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
        "bubble small text-ink shadow-[0_2px_8px_rgba(29,26,22,0.08),0_1px_2px_rgba(29,26,22,0.04)]",
        tail === "left" ? "rounded-br-[3px]" : "rounded-bl-[3px]"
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
      <BubbleTail side={tail} />
    </span>
  );
}
