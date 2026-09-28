import { Label, Marker } from "../ui/Primitives";
import { Reveal } from "../ui/Reveal";

type Intent = "resolve" | "lookup" | "human";

const DOT: Record<Intent, string> = {
  resolve: "var(--color-pass)",
  lookup: "var(--color-cite)",
  human: "var(--color-hold)",
};

const ROW_A: [string, Intent][] = [
  ["Where is my order?", "lookup"],
  ["Is the charcoal one back in stock?", "lookup"],
  ["Do you ship to Norway?", "resolve"],
  ["It says delivered but nothing came", "lookup"],
  ["Can I change the address?", "human"],
  ["What size am I if I'm normally a 10?", "resolve"],
  ["How long does the warranty run?", "resolve"],
  ["Refund still not showing", "human"],
];

const ROW_B: [string, Intent][] = [
  ["Cancel order #2481", "human"],
  ["Is this the 2024 model?", "resolve"],
  ["Do you do exchanges?", "resolve"],
  ["Two of the three arrived", "lookup"],
  ["Discount code won't apply", "resolve"],
  ["Can I pay on invoice?", "human"],
  ["When is the pre-order shipping?", "lookup"],
  ["Is it dishwasher safe?", "resolve"],
];

export function Coverage() {
  return (
    <section aria-label="Question volume" className="section-t pb-[var(--gap-block)]">
      <div className="shell">
        <Reveal>
          <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-baseline lg:gap-x-10">
            <div className="head-label lg:col-start-1 lg:row-start-1">
              <Marker />
              <Label>The queue</Label>
            </div>
            <h2 className="d2 max-w-[26ch] lg:col-span-2 lg:row-start-2">
              Every one of these arrives at 2am{" "}
              <span className="quiet">and expects an answer.</span>
            </h2>
            <p className="mt-5 max-w-[46ch] copy text-ink-70 lg:col-start-2 lg:row-start-1 lg:mt-0 lg:text-right">
              Most of it is the same few questions, over and over. The rest is
              why you still need people.
            </p>
          </div>
        </Reveal>
      </div>

      <div className="mt-14 md:mt-20">
        <div className="rule" />
        <div className="flex flex-col gap-2.5 py-7">
          <Row items={ROW_A} dur="76s" />
          <Row items={ROW_B} dur="94s" reverse />
        </div>
        <div className="rule" />
      </div>

      <div className="shell">
        <div className="mt-12 flex flex-wrap items-center gap-x-8 gap-y-3">
          <Legend tone="resolve">Answered from your pages and files</Legend>
          <Legend tone="lookup">Answered from your order details</Legend>
          <Legend tone="human">Passed to your team, with a summary</Legend>
        </div>
      </div>
    </section>
  );
}

function Row({
  items,
  dur,
  reverse,
}: {
  items: [string, Intent][];
  dur: string;
  reverse?: boolean;
}) {
  return (
    <div
      className={`marquee ${reverse ? "marquee-reverse" : ""}`}
      style={{ ["--dur" as string]: dur }}
      aria-hidden
    >
      {[0, 1].map((copy) => (
        <div key={copy} className="marquee-track">
          {items.map(([q, intent]) => (
            <span
              key={q}
              className="chip small text-ink-70"
            >
              <span
                className="chip-dot"
                style={{ background: DOT[intent] }}
              />
              {q}
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}

function Legend({
  tone,
  children,
}: {
  tone: Intent;
  children: React.ReactNode;
}) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className="chip-dot" style={{ background: DOT[tone] }} />
      <span className="m2 tracking-[0.1em] text-ink-70 uppercase">
        {children}
      </span>
    </span>
  );
}
