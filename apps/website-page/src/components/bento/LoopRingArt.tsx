import type { CSSProperties, ReactNode } from "react";
import { Status, cx } from "../ui/Primitives";
import { Sequence } from "./Sequence";
import {
  CheckLine,
  CustomerBubble,
  Dots,
  ReplyBubble,
  Surface,
} from "./pieces";

const STEPS = [
  "Customer asks",
  "Team replies",
  "Learn this",
  "Tested first",
  "Next customer gets it",
];
const N = STEPS.length;

// Each item runs the same cycle, started (N - s) steps early, so step s lights s steps after the first.
function phase(s: number): CSSProperties {
  return { ["--n" as string]: N, ["--d" as string]: (N - s) % N };
}

// Where step s sits on the ring, clockwise from the top, as a share of the ring's box.
function spot(s: number): CSSProperties {
  const a = (s / N) * 2 * Math.PI;
  return {
    left: `${(50 + 49.5 * Math.sin(a)).toFixed(2)}%`,
    top: `${(50 - 49.5 * Math.cos(a)).toFixed(2)}%`,
  };
}

function Card({ s, children }: { s: number; children: ReactNode }) {
  return (
    <Surface
      className={cx(
        "ring-anim ring-card flex flex-col gap-2.5 p-3.5",
        s === N - 1 && "ring-final",
      )}
      style={phase(s)}
    >
      <p className="m3 tracking-[0.06em] text-ink-55 uppercase @xl:hidden">
        {s + 1} · {STEPS[s]}
      </p>
      {children}
    </Surface>
  );
}

function Field({ k, children }: { k: string; children: ReactNode }) {
  return (
    <div>
      <p className="m3 tracking-[0.06em] text-ink-55 uppercase">{k}</p>
      <p className="mt-1 text-[12px] leading-[1.45] text-ink">{children}</p>
    </div>
  );
}

export function LoopRingArt() {
  return (
    <Sequence once={false} className="@container w-full">
      <div className="relative mx-auto flex w-full flex-col items-center gap-8 @xl:w-[440px]">
        <div className="relative aspect-square w-[min(240px,calc(100%-48px))] @xl:w-full">
          <svg
            viewBox="0 0 100 100"
            className="absolute inset-0 h-full w-full -rotate-90"
            aria-hidden
          >
            <circle
              cx="50"
              cy="50"
              r="49.5"
              fill="none"
              stroke="rgba(255,255,255,0.5)"
              strokeWidth="1.25"
              vectorEffect="non-scaling-stroke"
            />
            <circle
              className="ring-anim ring-arc"
              style={phase(0)}
              cx="50"
              cy="50"
              r="49.5"
              fill="none"
              stroke="#fff"
              strokeWidth="0.6"
              strokeLinecap="round"
              pathLength={100}
            />
          </svg>

          <ol className="absolute inset-0">
            {STEPS.map((t, s) => (
              <li
                key={t}
                className="ring-anim ring-pill absolute grid h-6 w-6 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full text-[11px] leading-none font-medium shadow-[0_0_0_1px_rgba(255,255,255,0.55)] backdrop-blur-[6px] @xl:h-auto @xl:w-auto @xl:px-3 @xl:py-[5px] @xl:text-[12.5px] @xl:leading-[1.25]"
                style={{ ...spot(s), ...phase(s) }}
              >
                <span aria-hidden className="@xl:hidden">
                  {s + 1}
                </span>
                <span className="sr-only @xl:not-sr-only @xl:whitespace-nowrap">
                  {t}
                </span>
              </li>
            ))}
          </ol>
        </div>

        <div className="seq-stack w-full max-w-[280px] @xl:absolute @xl:top-1/2 @xl:left-1/2 @xl:w-[236px] @xl:-translate-x-1/2 @xl:-translate-y-1/2">
          <Card s={0}>
            <CustomerBubble>Can I get my order gift wrapped?</CustomerBubble>
            <div className="mt-auto flex items-center justify-between gap-2">
              <Status tone="hold">Unclaimed</Status>
              <span className="m2 text-ink-55">ESC-7C21E0</span>
            </div>
          </Card>

          <Card s={1}>
            <p className="m3 tracking-[0.06em] text-ink-55 uppercase">
              Reply in the chat
            </p>
            <p className="text-[12.5px] leading-[1.45] text-ink">
              Yes! Gift wrapping is $3 per order. You can pick it at checkout.
            </p>
            <span className="mt-auto self-start rounded-full bg-paper-3 px-2.5 py-[3px] m2 text-ink-70">
              Turn it into an answer
            </span>
          </Card>

          <Card s={2}>
            <Field k="Customers ask">Can I get my order gift wrapped?</Field>
            <Field k="The agent will answer">
              Gift wrapping is $3 per order. Pick it at checkout.
            </Field>
            <span className="mt-auto self-start rounded-full bg-ink px-3 py-[4px] m2 text-paper">
              Learn this
            </span>
          </Card>

          <Card s={3}>
            <p className="flex items-center gap-2 m2 text-ink-70">
              <Dots className="text-pass" />
              Testing on 13 past questions…
            </p>
            <CheckLine>Nothing it knows disagrees</CheckLine>
            <CheckLine>Past questions still answered</CheckLine>
            <p className="mt-auto text-[11.5px] leading-[1.4] text-ink-55">
              It goes live by itself if it passes.
            </p>
          </Card>

          <Card s={4}>
            <div className="self-start">
              <Status tone="pass">Learned</Status>
            </div>
            <CustomerBubble>Do you do gift wrap?</CustomerBubble>
            <ReplyBubble>
              Yes — it&rsquo;s $3 per order. Pick it at checkout.
            </ReplyBubble>
          </Card>
        </div>
      </div>
    </Sequence>
  );
}
