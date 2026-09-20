import type { ReactNode } from "react";
import { Status, cx } from "../ui/Primitives";
import { Sequence } from "./Sequence";
import {
  CustomerBubble,
  Dots,
  Icon,
  ReplyBubble,
  SourceTag,
  Surface,
  SurfaceHead,
  at,
} from "./pieces";

function Tabs({ items, active }: { items: string[]; active: string }) {
  return (
    <div className="flex items-center gap-4 border-b border-[color:var(--color-line-soft)] px-4 pt-3 m2 text-ink-55">
      {items.map((t) => (
        <span
          key={t}
          className={cx(
            "pb-2.5",
            t === active && "border-b border-ink text-ink",
          )}
        >
          {t}
        </span>
      ))}
    </div>
  );
}

function NoteSection({
  heading,
  children,
}: {
  heading: string;
  children: ReactNode;
}) {
  return (
    <div>
      <p className="micro font-medium text-ink">
        <span className="mr-1.5 m2 text-ink-40">##</span>
        {heading}
      </p>
      <p className="mt-1 text-[12.5px] leading-[1.5] text-ink-70">{children}</p>
    </div>
  );
}

export function MemoryArt() {
  return (
    <div className="relative w-full max-w-[540px] pt-14 pb-28 sm:pt-12 sm:pb-24">
      <Surface className="relative w-full sm:w-[72%]">
        <Tabs items={["Notes", "Guidance"]} active="Notes" />
        <div className="flex flex-col gap-3.5 px-4 py-4">
          <NoteSection heading="Gift wrapping">
            Gift wrapping is $3 per order. Customers choose it at checkout.
          </NoteSection>
          <NoteSection heading="Opening hours">
            Our team replies Monday to Friday, 9am to 5pm Eastern.
          </NoteSection>
        </div>
        <div className="flex items-center gap-2 border-t border-[color:var(--color-line-soft)] px-3 py-2.5">
          <span className="flex-1 truncate rounded-[6px] bg-paper-2 px-2.5 py-1.5 text-[12px] text-ink-55">
            A quick fact, added under Quick notes.
          </span>
          <span className="shrink-0 rounded-full bg-ink px-3 py-[5px] m2 text-paper">
            Remember
          </span>
        </div>
      </Surface>

      <Surface className="absolute top-0 right-0 z-[1] w-[70%] max-w-[250px] p-3 sm:w-[44%]">
        <div className="flex items-center justify-between gap-2">
          <span className="m3 tracking-[0.06em] text-ink-55 uppercase">
            Guidance · Playbook
          </span>
          <Status tone="pass" dot={false}>
            Active
          </Status>
        </div>
        <p className="mt-2 text-[12px] leading-[1.45] text-ink">
          Always ask for the order number before checking a delivery.
        </p>
      </Surface>

      <div className="absolute right-0 bottom-0 z-[1] w-[82%] max-w-[300px] sm:w-[50%]">
        <ReplyBubble lifted>
          <p>
            Yes — gift wrapping is $3 per order. You can pick it at checkout.
          </p>
          <SourceTag icon="note" className="mt-2">
            Notes · Gift wrapping
          </SourceTag>
        </ReplyBubble>
      </div>
    </div>
  );
}

const QUESTIONS = [
  "Do you ship to Hawaii?",
  "Is Alaska extra?",
  "How long to Honolulu?",
];

export function GapsArt() {
  return (
    <Sequence className="w-full max-w-[360px] [--seq-step:900ms]">
      <Surface>
        <SurfaceHead
          title="Knowledge gaps"
          right={<span className="m2 text-hold">Nothing in your sources</span>}
        />
        <div className="px-4 pt-3.5 pb-3">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="micro font-medium text-ink">
                Shipping to Hawaii and Alaska
              </p>
              <p className="mt-1 m2 text-ink-55">
                First asked 6 days ago · last asked today
              </p>
            </div>
            <p className="shrink-0 text-right">
              <span className="block text-[22px] leading-none tracking-[-0.03em] text-ink">
                15
              </span>
              <span className="m3 text-ink-55">asks · 7 days</span>
            </p>
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {QUESTIONS.map((q) => (
              <span
                key={q}
                className="rounded-full bg-paper-2 px-2.5 py-[3px] text-[11.5px] text-ink-70 shadow-[inset_0_0_0_1px_rgba(38,38,38,0.06)]"
              >
                {q}
              </span>
            ))}
          </div>
          <div className="mt-3.5 flex items-center gap-2">
            <span className="rounded-full bg-ink px-3 py-[5px] m2 text-paper">
              I fixed this
            </span>
            <span className="rounded-full px-2 py-[5px] m2 text-ink-55 shadow-[inset_0_0_0_1px_rgba(38,38,38,0.12)]">
              Draft what to write
            </span>
          </div>
        </div>
        <div className="seq-stack border-t border-[color:var(--color-line-soft)] bg-[rgba(29,26,22,0.022)] px-4 py-3">
          <p
            className="seq-in seq-gone flex items-start gap-2 text-[12px] leading-[1.45] text-ink-70"
            style={at(1, 3)}
          >
            <Dots className="mt-[3px] text-pass" />
            Checking the fix — the agent is being asked this question again.
          </p>
          <p
            className="seq-in flex items-start gap-2 text-[12px] leading-[1.45] text-pass"
            style={at(3)}
          >
            <Icon name="check" className="mt-[2px] h-3.5 w-3.5" />
            Fix verified just now. We asked the question again and it was
            answered.
          </p>
        </div>
      </Surface>
    </Sequence>
  );
}

export function TestingArt() {
  return (
    <Surface className="w-full max-w-[360px]">
      <SurfaceHead
        title="Testing"
        right={<span className="m2 text-ink-55">Test chat</span>}
      />
      <div className="flex flex-col gap-3 px-4 py-4">
        <CustomerBubble>Do you ship to Canada?</CustomerBubble>
        <ReplyBubble>
          Yes. Orders to Canada usually arrive in 5–8 business days.
        </ReplyBubble>
        <div className="flex flex-wrap items-center gap-2">
          <Status tone="pass" dot={false}>
            Answer • 82% confidence
          </Status>
          <span className="m2 text-ink-55">Checked 3 things · 2.9s</span>
        </div>
        <div className="rounded-[6px] bg-paper-2 p-2.5 shadow-[inset_0_0_0_1px_rgba(38,38,38,0.05)]">
          <p className="m2 text-ink-70">Sources · 2</p>
          <div className="mt-2 flex flex-col gap-1.5">
            <SourceTag icon="link">Web page · Shipping policy</SourceTag>
            <SourceTag icon="doc">Document · Delivery FAQ.pdf</SourceTag>
          </div>
        </div>
      </div>
    </Surface>
  );
}

function Learned({
  title,
  status,
  tone,
  note,
}: {
  title: string;
  status: string;
  tone: "pass" | "hold" | "neutral";
  note: string;
}) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-[color:var(--color-line-soft)] px-4 py-3 last:border-0">
      <div className="min-w-0">
        <p className="truncate micro text-ink">{title}</p>
        <p className="mt-0.5 truncate m2 text-ink-55">{note}</p>
      </div>
      <Status tone={tone} dot={false}>
        {status}
      </Status>
    </div>
  );
}

export function QualityArt() {
  return (
    <Surface className="w-full max-w-[460px]">
      <SurfaceHead
        title="Improvement"
        right={<span className="m2 text-ink-55">Re-checked last night</span>}
      />
      <Learned
        title="Gift wrapping"
        status="Learned"
        tone="pass"
        note="Live for customers since 2 Oct."
      />
      <Learned
        title="Return window for sale items"
        status="Needs a look"
        tone="neutral"
        note="Needs a look before it goes live"
      />
      <Learned
        title="Engraving on gift orders"
        status="Still failing"
        tone="hold"
        note="Still failing after your fix."
      />
    </Surface>
  );
}
