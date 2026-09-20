import type { ReactNode } from "react";
import { Label, Marker } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";

export function SectionHead({
  label,
  first,
  second,
  lead,
}: {
  label: string;
  first: string;
  second: string;
  lead: ReactNode;
}) {
  return (
    <div className="grid grid-cols-1 gap-y-9 lg:grid-cols-12 lg:gap-x-[var(--gutter)]">
      <div className="lg:col-span-7">
        <Reveal>
          <div className="head-label">
            <Marker />
            <Label>{label}</Label>
          </div>
          <h2 className="d1">
            <Line>{first}</Line>
            <Line i={1}>
              <span className="quiet">{second}</span>
            </Line>
          </h2>
        </Reveal>
      </div>
      <div className="flex items-end lg:col-span-4 lg:col-start-9">
        <Reveal delay={90}>
          <p className="max-w-[40ch] lead text-ink-70">{lead}</p>
        </Reveal>
      </div>
    </div>
  );
}
