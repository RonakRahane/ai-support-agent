import { Button, Label, Marker, ModuleHead } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Boundary, SectionRules } from "../ui/Grid";
import { StatBand } from "../ui/StatBand";
import { SIGN_UP_URL } from "../links";
import { PLANS } from "./economicsData";
import { Benchmark } from "./EconomicsFigures";

export function Economics({ compactMobile = false }: { compactMobile?: boolean }) {
  return (
    <section id="pricing" className="relative isolate section-b">
      <SectionRules />
      <Boundary />
      <div className="shell pt-[var(--gap-block)]">
        <div className="grid grid-cols-1 gap-y-9 lg:grid-cols-12 lg:gap-x-[var(--gutter)]">
          <div className="lg:col-span-7">
            <Reveal>
              <div className="head-label">
                <Marker />
                <Label>Pricing</Label>
              </div>
              <h2 className="d1">
                <Line>Simple pricing.</Line>
                <Line i={1}>
                  <span className="quiet">Pay for answers, not hand-offs.</span>
                </Line>
              </h2>
            </Reveal>
          </div>
          <div className="flex items-end lg:col-span-4 lg:col-start-9">
            <Reveal delay={90}>
              <p className="max-w-[40ch] lead text-ink-70">
                Questo uses a few credits for each answer a customer gets.
                Handing a chat to your team, asking the customer a question or
                holding back an answer costs nothing.
              </p>
            </Reveal>
          </div>
        </div>

        {compactMobile && (
          <div className="mt-8 md:hidden">
            <p className="copy text-ink-70">
              Compare all four plans, monthly credits and included features.
            </p>
            <Button href="/pricing" variant="ink" className="mt-5 w-full">
              View plans and pricing
            </Button>
          </div>
        )}

        <div className={compactMobile ? "hidden md:block" : undefined}>
          <StatBand columns={3} className="block-t">
            <Benchmark v="7" k="Checks on every answer before it is sent" />
            <Benchmark v="2–5" k="Credits for an answer on the basic model" />
            <Benchmark v="0" k="Credits when it hands a chat to your team" />
          </StatBand>
          <div className="block-t">
            <ModuleHead meta="prices in USD, per month">Plans</ModuleHead>
          <div className="grid grid-cols-1 lg:grid-cols-4">
            {PLANS.map((p, i) => (
              <div
                key={p.name}
                className={`relative flex flex-col py-9 md:py-11 ${
                  i > 0
                    ? "border-t border-[color:var(--color-line)] lg:border-t-0 lg:border-l lg:pl-10"
                    : "lg:pr-10"
                } ${i > 0 && i < PLANS.length - 1 ? "lg:pr-10" : ""} ${
                  p.featured ? "" : ""
                }`}
              >
                <div className="flex items-center justify-between gap-3">
                  <h3 className="lead text-ink">{p.name}</h3>
                  {p.tag && (
                    <span className="shrink-0 rounded-full bg-ink px-2.5 py-[3px] m3 text-paper">
                      {p.tag}
                    </span>
                  )}
                </div>

                <div className="mt-7 flex items-baseline gap-1.5">
                  <span className="d2 leading-none">
                    {p.price}
                  </span>
                  <span className="micro text-ink-70">/month</span>
                </div>

                <div className="mt-5 flex flex-col gap-1 m2 text-ink-70">
                  <span>{p.credits}</span>
                  <span>{p.stores}</span>
                </div>

                <ul className="mt-8 flex flex-1 flex-col gap-3">
                  {p.items.map((it) => (
                    <li
                      key={it}
                      className="flex items-start gap-3 small text-ink-70"
                    >
                      <svg
                        viewBox="0 0 12 12"
                        className="mt-[6px] h-2.5 w-2.5 shrink-0 text-ink-28"
                        aria-hidden
                      >
                        <path
                          d="M1.5 6.4 4.4 9.3 10.5 2.8"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                      {it}
                    </li>
                  ))}
                </ul>

                <div className="mt-10">
                  <Button
                    href={SIGN_UP_URL}
                    variant={p.featured ? "ink" : "neutral"}
                    size="sm"
                    className="w-full"
                  >
                    {p.cta}
                  </Button>
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-col gap-2 border-t border-[color:var(--color-line)] py-6">
            <p className="max-w-[92ch] micro text-ink-70">
              Credits renew every month. Answers on a pro model use more
              credits, and the model picker shows each price. Reading a website
              page uses 1 credit, and learning checks use credits too. Sources
              and storage are shared by all your agents: files count at their
              size, and website pages and pasted text at the size of their text.
            </p>
            <p className="micro text-ink-70">
              Need more? Credit packs start at $15 for 1,000 credits.
            </p>
          </div>
          </div>
        </div>
      </div>
    </section>
  );
}
