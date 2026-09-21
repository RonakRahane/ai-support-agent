import { Label, Marker } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Boundary, SectionRules } from "../ui/Grid";
import { Plate } from "../ui/Field";
import { Dossier } from "./HandoffDossier";

const AI_HOLDS = [
  "Order and delivery status",
  "Policy and warranty lookups",
  "Sizing, stock and variant questions",
  "Account and order history questions",
  "Repeat questions, at 3am, in volume",
];

const PEOPLE_HOLD = [
  "The angry customer with a fair point",
  "Exceptions to your own policy",
  "Anything with money moving",
  "Relationships worth more than the ticket",
  "Judgement the evidence cannot make",
];

export function Handoff() {
  return (
    <section id="handoff" className="relative isolate section-b">
      <SectionRules />
      <Boundary />
      <div className="shell pt-[var(--gap-block)] pb-[var(--gap-block)]">
        <div className="grid grid-cols-1 gap-y-12 lg:grid-cols-12 lg:gap-x-[var(--gutter)]">
          <div className="lg:col-span-6">
            <Reveal>
              <div className="head-label">
                <Marker />
                <Label>When it stops</Label>
              </div>
              <h2 className="d1">
                <Line>A handoff,</Line>
                <Line i={1}>
                  <span className="quiet">not a dead end.</span>
                </Line>
              </h2>
            </Reveal>
          </div>
          <div className="flex items-end lg:col-span-5 lg:col-start-8">
            <Reveal delay={90}>
              <p className="max-w-[42ch] lead text-ink-70">
                When Questo stops, the customer is told what happens next, and
                your team gets a ticket with what they asked, why it stopped
                and what it already searched.
              </p>
            </Reveal>
          </div>
        </div>
      </div>

      <Plate hue="iris">
        <div className="plate-pad">
          <div className="mx-auto max-w-[700px]">
            <Dossier />
          </div>
        </div>
      </Plate>

      <div className="shell pt-[var(--gap-block)]">
        <Reveal>
          <div className="relative grid grid-cols-1 gap-x-[var(--gutter)] gap-y-12 sm:grid-cols-2">
            <span
              aria-hidden
              className="guide-dash-v absolute inset-y-0 left-1/2 hidden sm:block"
            />
            {[
              { label: "Questo handles", items: AI_HOLDS, tone: "text-ink-70" },
              { label: "Your team handles", items: PEOPLE_HOLD, tone: "text-ink" },
            ].map((col) => (
              <div key={col.label} className="sm:px-[calc(var(--gutter)/2)]">
                <div className="boundary" />
                <Label className="mt-6 mb-6 block">{col.label}</Label>
                <ul className="flex flex-col">
                  {col.items.map((x) => (
                    <li
                      key={x}
                      className={`border-b border-[color:var(--color-grid)] py-3.5 copy last:border-0 ${col.tone}`}
                    >
                      {x}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}
