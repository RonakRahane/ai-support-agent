"use client";

import { useEffect, useRef, useState } from "react";
import { cx } from "../ui/Primitives";
import { Dots, Icon, type IconName } from "./pieces";

const QUESTION =
  "Hi! Order #1001 says delivered but it isn’t here. I ordered with mk@example.com.";
const ANSWER =
  "The carrier marked #1001 as delivered today at 11:04. Parcels marked delivered but missing are covered for 14 days, so if it still hasn’t turned up, our team can open a claim for you.";
const WORDS = ANSWER.split(" ");

// One loop's timeline in ms; the labels are the widget's real wording.
const TYPE_START = 400;
const CHAR_MS = 24;
const SEND = TYPE_START + QUESTION.length * CHAR_MS + 250;
const WORK = SEND + 300;
const PHASES: [number, string][] = [
  [WORK, "Reading your question"],
  [WORK + 700, "Searching the help docs"],
  [WORK + 1800, "Checking your order"],
  [WORK + 2900, "Checking the answer"],
  [WORK + 4300, "Making sure the sources agree"],
];
const STEPS: [number, string][] = [
  [WORK + 1650, "Searched the help docs · 2 matches"],
  [WORK + 2750, "Checked order #1001"],
  [WORK + 4900, "Verified against 2 sources"],
];
const STREAM = WORK + 2950;
const WORD_MS = 34;
const DONE = WORK + 5100;
const SOURCES = DONE + 350;
const END = DONE + 5200;
const FADE = 450;
// The summary line reads 3.4s, so the working clock is scaled to land on it.
const SECONDS = 3.4;

const ENTER = "animate-[seqIn_420ms_var(--ease-out-quint)_both]";

function Chip({ icon, children }: { icon: IconName; children: string }) {
  return (
    <span className="inline-flex items-center gap-2.5 rounded-full bg-white py-[6px] pr-4 pl-[6px] text-[13.5px] text-ink shadow-[0_10px_28px_-14px_rgba(8,9,16,0.6)]">
      <span className="grid h-[26px] w-[26px] shrink-0 place-items-center rounded-full bg-cite text-white">
        <Icon name={icon} className="h-[13px] w-[13px]" />
      </span>
      {children}
    </span>
  );
}

export function ChatArt() {
  const ref = useRef<HTMLDivElement | null>(null);
  // null is the finished chat; a number is the time into the current loop.
  const [t, setT] = useState<number | null>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    let raf = 0;
    let start = 0;
    let last = 0;
    let running = false;

    const frame = (now: number) => {
      if (!start) start = now;
      let elapsed = now - start;
      if (elapsed > END + FADE) {
        start = now;
        elapsed = 0;
      }
      // About 30 frames a second is plenty for typing and streaming.
      if (now - last > 32) {
        last = now;
        setT(elapsed);
      }
      raf = requestAnimationFrame(frame);
    };

    // Starts a little before the card is visible, so the reset to an empty chat happens off screen.
    const io = new IntersectionObserver(
      (entries) => {
        const visible = entries.some((e) => e.isIntersecting);
        if (visible && !running) {
          running = true;
          start = 0;
          raf = requestAnimationFrame(frame);
        } else if (!visible && running) {
          running = false;
          cancelAnimationFrame(raf);
          setT(null);
        }
      },
      { rootMargin: "25% 0px 25% 0px" },
    );
    io.observe(node);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
    };
  }, []);

  const live = t !== null;
  const fading = live && t >= END;

  return (
    <div ref={ref} className="grid w-full max-w-[540px]">
      {/* An invisible copy of the finished chat holds the height, so the live chat grows without moving anything. */}
      <div aria-hidden className="invisible [grid-area:1/1]">
        <Messages now={Infinity} live={false} />
      </div>
      <div
        className={cx(
          "self-end transition-opacity duration-[450ms] [grid-area:1/1]",
          fading && "opacity-0",
        )}
      >
        <Messages now={t ?? Infinity} live={live} />
      </div>
    </div>
  );
}

const BUBBLE = "text-[15px] leading-[1.5] sm:text-[16px]";

function Messages({ now, live }: { now: number; live: boolean }) {
  const typing = live && now >= TYPE_START && now < SEND;
  const question = typing
    ? QUESTION.slice(0, Math.max(1, Math.floor((now - TYPE_START) / CHAR_MS)))
    : QUESTION;
  const working = live && now >= WORK && now < DONE;
  const done = now >= DONE;
  const label = PHASES.filter(([at]) => now >= at).at(-1)?.[1] ?? "";
  const seconds = Math.floor(((now - WORK) / (DONE - WORK)) * SECONDS);
  const steps = STEPS.filter(([at]) => now >= at);
  const words = done
    ? WORDS.length
    : Math.max(0, Math.min(WORDS.length, Math.floor((now - STREAM) / WORD_MS)));

  return (
    <div className="flex flex-col gap-3 sm:gap-3.5">
      {(!live || now >= TYPE_START) && (
        <div className="flex justify-end">
          <p
            className={cx(
              "max-w-[86%] rounded-[26px] border border-white/45 bg-white/[0.04] px-5 py-3 text-white",
              BUBBLE,
              live && ENTER,
            )}
          >
            {question}
            {typing && (
              <span className="ml-px inline-block h-[1em] w-px translate-y-[2px] animate-pulse bg-white" />
            )}
          </p>
        </div>
      )}

      {working && (
        <div className="flex flex-col gap-1.5 pl-1">
          <p className="flex items-center gap-2.5 m1 text-white/85">
            <Dots className="text-white" />
            {label}
            {seconds >= 1 ? ` · ${seconds}s` : ""}
          </p>
          {steps.map(([at, text]) => (
            <p
              key={at}
              className={cx("flex items-center gap-2 m2 text-white/70", ENTER)}
            >
              <Icon name="check" className="h-[11px] w-[11px] text-white/85" />
              {text}
            </p>
          ))}
        </div>
      )}

      {done && (
        <p className="flex items-center gap-2 pl-1 m1 text-white/80">
          <span className="text-[#a9dcb6]">&gt;</span>
          Checked 3 things · 3.4s
        </p>
      )}

      {words > 0 && (
        <div className="flex justify-start">
          <p
            className={cx(
              "max-w-[92%] rounded-[26px] bg-white px-5 py-3.5 shadow-[0_12px_32px_-14px_rgba(8,9,16,0.55)] transition-colors duration-300",
              BUBBLE,
              done ? "text-ink" : "text-ink/45",
            )}
          >
            {WORDS.slice(0, words).join(" ")}
          </p>
        </div>
      )}

      {now >= SOURCES && (
        <div className={cx("flex flex-col items-start gap-2", live && ENTER)}>
          <p className="pl-1 m2 text-white/70">Sources (2)</p>
          <div className="flex flex-wrap gap-2">
            <Chip icon="store">Order #1001 (live store data)</Chip>
            <Chip icon="doc">Lost parcel policy</Chip>
          </div>
        </div>
      )}
    </div>
  );
}
