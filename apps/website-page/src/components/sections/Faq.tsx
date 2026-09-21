"use client";

import { useState } from "react";
import { Label, Marker, cx } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Boundary, SectionRules } from "../ui/Grid";
import { FAQ_ITEMS } from "./faqItems";

export function Faq() {
  const [open, setOpen] = useState<number | null>(0);

  return (
    <section id="faq" className="relative isolate section-b">
      <SectionRules />
      <Boundary />
      <div className="shell pt-[var(--gap-block)]">
        <div className="grid grid-cols-1 gap-y-10 lg:grid-cols-12 lg:gap-x-[var(--gutter)]">
          <div className="lg:col-span-4">
            <Reveal>
              <div className="head-label">
                <Marker />
                <Label>Questions</Label>
              </div>
              <h2 className="d1">
                <Line>The things buyers ask</Line>
                <Line i={1}>
                  <span className="quiet">before they trust it.</span>
                </Line>
              </h2>
            </Reveal>
          </div>

          <div className="lg:col-span-7 lg:col-start-6">
            <Reveal delay={80}>
              <div className="rule-dots" />
              {FAQ_ITEMS.map((it, i) => {
                const isOpen = open === i;
                return (
                  <div key={it.q} className="rule-dots-b">
                    <h3>
                      <button
                        type="button"
                        onClick={() => setOpen(isOpen ? null : i)}
                        aria-expanded={isOpen}
                        aria-controls={`faq-panel-${i}`}
                        className="group flex w-full items-start justify-between gap-8 py-6 text-left"
                      >
                        <span
                          className={cx(
                            "max-w-[46ch] lead tracking-[-0.014em] transition-colors duration-200",
                            isOpen
                              ? "text-ink"
                              : "text-ink-70 group-hover:text-ink",
                          )}
                        >
                          {it.q}
                        </span>
                        <span className="relative mt-[8px] h-3 w-3 shrink-0">
                          <span className="absolute top-1/2 left-0 h-px w-3 -translate-y-1/2 bg-ink-40" />
                          <span
                            className={cx(
                              "absolute top-0 left-1/2 h-3 w-px -translate-x-1/2 bg-ink-40 transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
                              isOpen ? "scale-y-0" : "scale-y-100",
                            )}
                          />
                        </span>
                      </button>
                    </h3>
                    <div
                      id={`faq-panel-${i}`}
                      role="region"
                      className={cx(
                        "grid transition-[grid-template-rows,opacity] duration-400 ease-[cubic-bezier(0.22,1,0.36,1)]",
                        isOpen
                          ? "grid-rows-[1fr] opacity-100"
                          : "grid-rows-[0fr] opacity-0",
                      )}
                    >
                      <div className="overflow-hidden">
                        <p className="max-w-[62ch] pb-7 copy text-ink-70">
                          {it.a}
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </Reveal>
          </div>
        </div>
      </div>
    </section>
  );
}
