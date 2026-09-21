// id "gate" keeps the footer's "How it works" link working.

import { Boundary, SectionRules } from "../ui/Grid";
import { BentoCard, BentoGrid, Stage } from "../bento/Bento";
import { SectionHead } from "../bento/SectionHead";
import {
  CheckLine,
  CustomerBubble,
  ReplyBubble,
  SourceTag,
  Surface,
  SurfaceHead,
} from "../bento/pieces";
import { cx } from "../ui/Primitives";

const CHECKLIST = [
  "Create an agent",
  "Give it something to read",
  "Ask it a question",
  "Register your domain",
  "Put the snippet on your site",
];

function ReadArt() {
  return (
    <Surface className="w-full max-w-[320px]">
      <SurfaceHead title="Sources" />
      <div className="flex flex-col gap-2.5 px-4 py-3.5">
        <CheckLine>northbound.example · whole site</CheckLine>
        <CheckLine>Returns policy.pdf</CheckLine>
        <CheckLine>Opening hours · pasted text</CheckLine>
        <CheckLine>Shopify · connected</CheckLine>
      </div>
    </Surface>
  );
}

function TestArt() {
  return (
    <Surface className="w-full max-w-[320px]">
      <SurfaceHead
        title="Testing"
        right={<span className="m2 text-ink-55">Test chat</span>}
      />
      <div className="flex flex-col gap-3 px-4 py-4">
        <CustomerBubble>Can I return a sale item?</CustomerBubble>
        <ReplyBubble>
          Yes, within 30 days, as long as it&rsquo;s unworn.
        </ReplyBubble>
        <SourceTag icon="doc" className="self-start">
          Returns policy.pdf
        </SourceTag>
      </div>
    </Surface>
  );
}

const TABS = ["HTML", "Shopify", "WordPress", "Tag Manager"];

function InstallArt() {
  return (
    <Surface className="w-full max-w-[340px]">
      <div className="flex items-center gap-3 overflow-hidden border-b border-[color:var(--color-line-soft)] px-4 pt-3 m2 whitespace-nowrap text-ink-55">
        {TABS.map((t) => (
          <span
            key={t}
            className={cx(
              "pb-2.5",
              t === "Shopify" && "border-b border-ink text-ink",
            )}
          >
            {t}
          </span>
        ))}
      </div>
      <div className="px-4 py-3.5">
        <p className="rounded-[6px] bg-paper-2 px-3 py-2.5 m2 leading-[1.6] break-all text-ink-70 shadow-[inset_0_0_0_1px_rgba(38,38,38,0.05)]">
          &lt;script src=&quot;…/widget.js&quot; data-agent-id=&quot;wk_…&quot;
          async&gt;&lt;/script&gt;
        </p>
        <div className="mt-3 flex items-center justify-between gap-3">
          <span className="truncate m2 text-ink-55">
            Registered domains: northbound.example
          </span>
          <span className="shrink-0 rounded-full bg-ink px-3 py-[4px] m2 text-paper">
            Copy
          </span>
        </div>
      </div>
    </Surface>
  );
}

export function Setup() {
  return (
    <section id="gate" className="relative isolate section-open">
      <SectionRules />
      <Boundary />
      <div className="shell pt-[var(--gap-block)]">
        <SectionHead
          label="Setup"
          first="Live on your website"
          second="in three steps."
          lead="Nothing to build. Add what you know, test it, then paste one line into your website or your Shopify theme."
        />

        <BentoGrid className="block-t">
          <BentoCard
            label="Step 1"
            title="Add what you know"
            body="Your website, PDF or text files and a few notes. Connect Shopify for your policies and orders."
            md={6}
            lg={4}
          >
            <Stage>
              <ReadArt />
            </Stage>
          </BentoCard>
          <BentoCard
            label="Step 2"
            title="Test it"
            body="Ask it the hard questions in your dashboard and see which sources it used, before any customer does."
            md={3}
            lg={4}
          >
            <Stage>
              <TestArt />
            </Stage>
          </BentoCard>
          <BentoCard
            label="Step 3"
            title="Put it on your website"
            body="Paste one line into your site. There are step-by-step guides for Shopify, WordPress, Tag Manager and React, and it only runs on the websites you list."
            md={3}
            lg={4}
          >
            <Stage>
              <InstallArt />
            </Stage>
          </BentoCard>
        </BentoGrid>

        <div className="mt-8 flex flex-col gap-4 border-t border-[color:var(--color-line)] pt-6 lg:flex-row lg:items-baseline lg:gap-10">
          <p className="shrink-0 eyebrow text-ink-40">
            Your dashboard checklist
          </p>
          <ol className="flex flex-wrap gap-x-6 gap-y-2.5">
            {CHECKLIST.map((c, i) => (
              <li
                key={c}
                className="flex items-baseline gap-2 small text-ink-70"
              >
                <span className="m2 text-ink-55 tabular-nums">{i + 1}</span>
                {c}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
