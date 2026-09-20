import type { ReactNode } from "react";
import { Status, cx } from "../ui/Primitives";
import { Sequence } from "./Sequence";
import {
  CheckLine,
  Icon,
  ReplyBubble,
  Surface,
  SurfaceHead,
  at,
  type IconName,
} from "./pieces";

function Row({
  k,
  v,
  tone = "text-ink-70",
}: {
  k: string;
  v: ReactNode;
  tone?: string;
}) {
  return (
    <div className="flex items-baseline gap-3 m2">
      <span className="w-[74px] shrink-0 text-ink-55">{k}</span>
      <span className={cx("min-w-0 truncate", tone)}>{v}</span>
    </div>
  );
}

export function OrderArt() {
  return (
    <div className="relative w-full max-w-[340px] pt-3">
      <span className="chip absolute top-0 right-4 z-[2] m2 text-ink-70">
        <Icon name="lock" className="text-pass" />
        Read only
      </span>
      <Surface>
        <SurfaceHead
          title="Order #1001 · Shopify"
          right={<Status tone="pass">Delivered</Status>}
        />
        <div className="flex flex-col gap-2 px-4 py-3.5">
          <Row k="Payment" v="Paid" />
          <Row k="Delivered" v="Today, 11:04" />
          <Row k="Carrier" v="UPS · tracking 1Z84…0417" />
          <Row k="Items" v="Linen overshirt (M), Canvas tote" />
        </div>
        <div className="flex items-center gap-2 border-t border-[color:var(--color-line-soft)] bg-[rgba(29,26,22,0.022)] px-4 py-2.5 m2 text-ink-55">
          <Icon name="person" />
          Shared only when the order number and email match
        </div>
      </Surface>
      <div className="mt-3 flex flex-wrap justify-center gap-1.5">
        {["Refund", "Cancel", "Edit the order"].map((x) => (
          <span
            key={x}
            className="inline-flex items-center gap-1.5 rounded-full bg-hold-tint px-2.5 py-[3px] m2 text-hold"
          >
            <svg viewBox="0 0 10 10" className="h-[7px] w-[7px]" aria-hidden>
              <path
                d="M2 2 8 8M8 2 2 8"
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinecap="round"
              />
            </svg>
            {x}
          </span>
        ))}
      </div>
    </div>
  );
}

function SourceRow({
  icon,
  title,
  meta,
}: {
  icon: IconName;
  title: string;
  meta: string;
}) {
  return (
    <div className="flex items-start gap-2.5 px-4 py-2.5">
      <span className="mt-[2px] grid h-5 w-5 shrink-0 place-items-center rounded-[5px] bg-cite-tint text-cite">
        <Icon name={icon} />
      </span>
      <span className="min-w-0">
        <span className="block truncate micro text-ink">{title}</span>
        <span className="block truncate m2 text-ink-55">{meta}</span>
      </span>
    </div>
  );
}

export function SourcesArt() {
  return (
    <div className="flex w-full max-w-[340px] flex-col gap-3">
      <ReplyBubble>
        Orders over $75 ship free within the US, and most arrive in 3–5 business
        days.
      </ReplyBubble>
      <Surface className="ml-6">
        <div className="flex items-center justify-between gap-3 border-b border-[color:var(--color-line-soft)] px-4 py-2.5">
          <span className="m2 text-ink-70">Sources (2)</span>
          <Icon name="chevron" className="-rotate-90 text-ink-55" />
        </div>
        <SourceRow
          icon="link"
          title="Shipping policy"
          meta="northbound.example/policies/shipping-policy"
        />
        <div className="mx-4 h-px bg-[color:var(--color-line-soft)]" />
        <SourceRow icon="doc" title="Delivery FAQ.pdf" meta="Document" />
      </Surface>
    </div>
  );
}

const CHECKS = [
  "No internal details showing",
  "No two sources disagree",
  "Sure enough for your setting",
  "Backed by a source",
  "The source is your own",
  "Matches what the source says",
  "Passes your safety rules",
];

export function ChecksArt() {
  return (
    <Sequence className="w-full max-w-[340px] [--seq-step:300ms]">
      <Surface>
        <SurfaceHead
          title="Before it's sent"
          right={
            <span className="seq-stack justify-items-end">
              <span className="seq-gone" style={at(0, CHECKS.length + 1)}>
                <Status tone="neutral">Checking</Status>
              </span>
              <span className="seq-in" style={at(CHECKS.length + 1)}>
                <Status tone="pass">Sent</Status>
              </span>
            </span>
          }
        />
        <div className="flex flex-col gap-2.5 px-4 py-3.5">
          {CHECKS.map((c, i) => (
            <CheckLine key={c} tickAt={i + 1}>
              {c}
            </CheckLine>
          ))}
        </div>
      </Surface>
    </Sequence>
  );
}

function Segmented({ options, active }: { options: string[]; active: string }) {
  return (
    <span className="inline-flex rounded-full bg-paper-3 p-[2px]">
      {options.map((o) => (
        <span
          key={o}
          className={cx(
            "rounded-full px-2 py-[2px] m3",
            o === active
              ? "bg-surface text-ink shadow-[0_0_0_1px_rgba(38,38,38,0.08)]"
              : "text-ink-55",
          )}
        >
          {o}
        </span>
      ))}
    </span>
  );
}

function Setting({ k, children }: { k: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="m2 text-ink-55">{k}</span>
      {children}
    </div>
  );
}

const SWATCHES = ["#262626", "#e2833f", "#3d5f44", "#414a75", "#9a4b24"];

export function DesignArt() {
  return (
    <div className="relative w-full max-w-[340px] pb-14">
      <Surface className="w-[88%]">
        <SurfaceHead title="Design" />
        <div className="flex flex-col gap-2.5 px-4 py-3.5">
          <Setting k="Launcher">
            <Segmented options={["Bubble", "Search bar"]} active="Search bar" />
          </Setting>
          <Setting k="Panel">
            <Segmented options={["Light", "Dark"]} active="Light" />
          </Setting>
          <Setting k="Background">
            <Segmented
              options={["Solid", "Liquid glass"]}
              active="Liquid glass"
            />
          </Setting>
          <Setting k="Color">
            <span className="flex items-center gap-1.5">
              {SWATCHES.map((c, i) => (
                <span
                  key={c}
                  className={cx(
                    "h-3.5 w-3.5 rounded-full",
                    i === 1 &&
                      "ring-2 ring-ink ring-offset-2 ring-offset-surface",
                  )}
                  style={{ background: c }}
                />
              ))}
            </span>
          </Setting>
        </div>
      </Surface>
      <div className="absolute right-0 bottom-0 flex w-[80%] items-center gap-2 rounded-full bg-surface py-1.5 pr-1.5 pl-4 lift-3">
        <span className="m2 text-pass">&gt;</span>
        <span className="flex-1 truncate text-[13px] text-ink-55">
          Ask a question
        </span>
        <Icon name="mic" className="h-3.5 w-3.5 text-ink-55" />
        <span className="grid h-7 w-7 place-items-center rounded-full bg-ink text-paper">
          <Icon name="up" className="h-3.5 w-3.5" />
        </span>
      </div>
    </div>
  );
}
