import { Label, Marker } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Boundary, SectionRules } from "../ui/Grid";
import { Plate } from "../ui/Field";
import { StatBand } from "../ui/StatBand";

const STEPS = [
  {
    n: "Read the question",
    v: "order not received",
    note: "Order #1001 says delivered but nothing arrived",
  },
  {
    n: "Searched the help docs",
    v: "2 matches",
    note: "Lost parcel policy · Shipping FAQ",
  },
  {
    n: "Checked order #1001",
    v: "email matched",
    note: "Delivered today at 11:04 · read only",
  },
  {
    n: "Wrote the answer",
    v: "2 sources",
    note: "Lost parcel policy · Order #1001",
  },
  {
    n: "Checked the answer",
    v: "7 of 7",
    note: "every check passed, so it was sent",
  },
];

export function Traces() {
  return (
    <section id="traces" className="relative isolate section-b">
      <SectionRules />
      <Boundary />
      <div className="shell section-t pb-[var(--gap-block)]">
        <div className="grid grid-cols-1 gap-y-9 lg:grid-cols-12 lg:gap-x-[var(--gutter)]">
          <div className="lg:col-span-7">
            <Reveal>
              <div className="head-label">
                <Marker />
                <Label>Every step, on record</Label>
              </div>
              <h2 className="d1">
                <Line>&ldquo;Why did it say that?&rdquo;</Line>
                <Line i={1}>
                  <span className="quiet">Open the answer.</span>
                </Line>
              </h2>
            </Reveal>
          </div>
          <div className="flex items-end lg:col-span-4 lg:col-start-9">
            <Reveal delay={90}>
              <p className="max-w-[40ch] lead text-ink-70">
                Open any answer to see what the customer asked, what Questo read
                and looked up, how sure it was and which checks it passed. Each
                answer keeps this record for 7 to 90 days, depending on your
                plan.
              </p>
            </Reveal>
          </div>
        </div>
      </div>

      <Plate hue="mist">
        <div className="plate-pad">
          <div className="overflow-hidden rounded-[8px] bg-[rgba(255,255,255,0.72)] ring-1 ring-[rgba(38,38,38,0.08)]">
            <div className="flex flex-col gap-3 border-b border-[color:var(--color-line-soft)] px-5 py-4 sm:flex-row sm:items-center sm:justify-between md:px-8">
              <div className="flex min-w-0 flex-wrap items-center gap-4">
                <span className="eyebrow text-ink-55">One answer</span>
                <span className="micro text-ink-70">
                  &ldquo;Order #1001 says delivered but nothing arrived. I
                  ordered with mk@example.com — where is it?&rdquo;
                </span>
              </div>
              <div className="flex shrink-0 items-center gap-5 m2 text-ink-55">
                <span>2 credits</span>
                <span className="rounded-full bg-pass-tint px-2.5 py-1 text-[9.5px] tracking-[0.1em] text-pass uppercase">
                  answered
                </span>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12">
              <div className="border-b border-[color:var(--color-line-soft)] px-5 py-7 md:px-8 lg:col-span-5 lg:border-r lg:border-b-0">
                <Label className="mb-6">What it did</Label>
                <div className="relative">
                  <span
                    aria-hidden
                    className="absolute top-2 bottom-3 left-[3px] w-px bg-[color:var(--color-line)]"
                  />
                  <ol className="relative flex flex-col">
                    {STEPS.map((step) => (
                      <li key={step.n} className="relative pb-6 pl-7 last:pb-0">
                        <span className="absolute top-[6px] left-0 h-[7px] w-[7px] rounded-full bg-pass" />
                        <div className="flex items-baseline justify-between gap-3">
                          <span className="micro text-ink">{step.n}</span>
                          <span className="m2 text-ink-55 tabular-nums">
                            {step.v}
                          </span>
                        </div>
                        <p className="mt-1.5 m2 text-ink-55">{step.note}</p>
                      </li>
                    ))}
                  </ol>
                </div>

                <div className="mt-8 border-t border-[color:var(--color-line-soft)] pt-5">
                  <Label className="mb-3">Limits on every answer</Label>
                  <div className="flex flex-col gap-2.5 m2">
                    <Bar label="steps" value="3 of 5" pct={60} />
                    <Bar label="time" value="3.4s of 90s" pct={4} />
                  </div>
                </div>
              </div>

              <div className="px-5 py-7 md:px-8 lg:col-span-7">
                <Label className="mb-6">What it kept</Label>

                <Group title="The question">
                  <KV k="about" v="order not received" accent />
                  <KV k="order" v="#1001 · order number and email matched" />
                </Group>

                <Group title="Sources used">
                  <KV k="Lost parcel policy" v="your policy page" />
                  <KV k="Order #1001" v="live store data" accent />
                </Group>

                <Group title="How sure it was">
                  <KV k="confidence" v="91%" accent />
                  <KV k="your setting" v="refuse below 35%" />
                </Group>

                <Group title="Checks" last>
                  <KV k="passed" v="7 of 7" pass />
                  <KV k="internal details" v="none showing" pass />
                  <KV k="cost" v="2 credits" />
                </Group>
              </div>
            </div>
          </div>
        </div>
      </Plate>

      <div className="shell block-t">
        <StatBand columns={4}>
          {[
            ["Held-back answers", "every one, with the reason it was stopped"],
            ["Hand-off reasons", "why each chat went to a person"],
            ["Most-asked questions", "what your customers ask about most"],
            ["Cost per answer", "the credits each answer used"],
          ].map(([t, d]) => (
            <div key={t}>
              <p className="lead text-ink">{t}</p>
              <p className="mt-1.5 micro text-ink-70">{d}</p>
            </div>
          ))}
        </StatBand>
      </div>
    </section>
  );
}

function Group({
  title,
  children,
  last,
}: {
  title: string;
  children: React.ReactNode;
  last?: boolean;
}) {
  return (
    <div
      className={`grid grid-cols-1 gap-2.5 py-4 sm:grid-cols-12 sm:gap-6 ${
        last ? "" : "border-b border-[color:var(--color-line-soft)]"
      }`}
    >
      <span className="eyebrow text-ink-55 sm:col-span-4 sm:pt-[2px]">
        {title}
      </span>
      <div className="flex flex-col gap-2 sm:col-span-8">{children}</div>
    </div>
  );
}

function KV({
  k,
  v,
  accent,
  pass,
}: {
  k: string;
  v: string;
  accent?: boolean;
  pass?: boolean;
}) {
  return (
    <div className="flex flex-col gap-0.5 m2 sm:flex-row sm:items-baseline sm:gap-3">
      <span className="truncate text-ink-55">{k}</span>
      <span className="hidden h-px flex-1 translate-y-[-2px] bg-[color:var(--color-line-soft)] sm:block" />
      <span
        className={`sm:shrink-0 sm:text-right ${
          pass ? "text-pass" : accent ? "text-hold" : "text-ink-70"
        }`}
      >
        {v}
      </span>
    </div>
  );
}

function Bar({
  label,
  value,
  pct,
}: {
  label: string;
  value: string;
  pct: number;
}) {
  return (
    <div className="flex items-center gap-4">
      <span className="w-[70px] shrink-0 text-ink-55">{label}</span>
      <span className="h-[3px] flex-1 overflow-hidden bg-[color:var(--color-line)]">
        <span
          className="block h-full bg-hold"
          style={{ width: `${Math.max(pct, 2)}%` }}
        />
      </span>
      <span className="shrink-0 text-ink-55 tabular-nums">{value}</span>
    </div>
  );
}
