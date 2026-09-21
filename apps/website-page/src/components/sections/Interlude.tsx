import { Reveal } from "../ui/Reveal";
import { Boundary } from "../ui/Grid";

const HARD: string[] = [
  "Will this interact with my medication?",
  "Can you make an exception this once?",
  "My card was charged twice",
  "Is it safe for a six-month-old?",
  "Can it arrive before the funeral?",
  "Am I still covered after the repair?",
];

export function Interlude() {
  return (
    <section className="pb-[var(--gap-block)]">
      <Boundary dotted className="pb-12" />

      <div className="shell">
        <Reveal>
          <p className="d1 mx-auto max-w-[24ch] text-center">
            Every support agent meets a question{" "}
            <span className="quiet">it should not answer.</span>
          </p>
        </Reveal>

        <div className="mt-[var(--gap-label)] md:mt-12">
          <ul className="mx-auto flex max-w-[860px] flex-wrap items-center justify-center gap-2.5">
            {HARD.map((q, i) => (
              <li
                key={q}
                className="chip bubble-float small text-ink-70"
                style={{
                  ["--per" as string]: `${7 + (i % 3) * 1.4}s`,
                  ["--lag" as string]: `${i * 0.45}s`,
                  ["--rise" as string]: i % 2 ? "-7px" : "-11px",
                }}
              >
                <span
                  className="chip-dot"
                  style={{ background: "var(--color-hold)" }}
                />
                {q}
              </li>
            ))}
          </ul>
        </div>

        <Reveal delay={220}>
          <p className="mx-auto mt-14 max-w-[42ch] text-center lead text-ink-70">
            Questo knows when to stop and bring in a person.
          </p>
        </Reveal>
      </div>

      <Boundary dotted className="pt-12" />
    </section>
  );
}
