import type { ReactNode } from "react";
import { Label, cx } from "../ui/Primitives";
import { Field } from "../ui/Field";

// Full class strings, so Tailwind can see every class it has to generate.
const MD = { 3: "md:col-span-3", 6: "md:col-span-6" } as const;
const LG = {
  4: "lg:col-span-4",
  5: "lg:col-span-5",
  6: "lg:col-span-6",
  7: "lg:col-span-7",
  12: "lg:col-span-12",
} as const;

export function BentoGrid({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cx(
        "grid grid-cols-1 gap-4 md:grid-cols-6 md:gap-5 lg:grid-cols-12",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function BentoCard({
  label,
  title,
  body,
  tag,
  children,
  md = 6,
  lg = 12,
  tall,
  className,
}: {
  label: string;
  title: string;
  body: ReactNode;
  tag?: string;
  children: ReactNode;
  md?: keyof typeof MD;
  lg?: keyof typeof LG;
  tall?: boolean;
  className?: string;
}) {
  return (
    <article
      className={cx(
        "tile grain grain-soft relative flex flex-col overflow-hidden rounded-[8px]",
        MD[md],
        LG[lg],
        tall && "lg:row-span-2",
        className,
      )}
    >
      {/* z-[4] keeps the card text and drawing above the tile's grain layers (z 2 and 3). */}
      <div className="relative z-[4] px-5 pt-6 sm:px-7 sm:pt-7">
        <div className="flex items-center justify-between gap-3">
          <Label>{label}</Label>
          {tag && <span className="m2 text-ink-55">{tag}</span>}
        </div>
        <h3 className="d3 mt-5 max-w-[20ch]">{title}</h3>
        <p className="mt-3 max-w-[46ch] small text-ink-70">{body}</p>
      </div>
      <div
        aria-hidden
        className="relative z-[4] flex flex-1 flex-col justify-end px-3 pt-8 pb-3 sm:px-4 sm:pb-4"
      >
        {children}
      </div>
    </article>
  );
}

// Slate ends dark, so its text is white; clay ends light, so its text is ink.
// Moss is pale at the edges, so its white text sits on a dark scrim.
const TEXT_ON = {
  slate: { soft: "text-white/60", title: "text-white", body: "text-white/80", scrim: false },
  clay: { soft: "text-ink-55", title: "text-ink", body: "text-ink-80", scrim: false },
  moss: { soft: "text-white/70", title: "text-white", body: "text-white/85", scrim: true },
} as const;

export function ArtCard({
  hue,
  label,
  title,
  body,
  tag,
  children,
  md = 6,
  lg = 12,
  tall,
  className,
}: {
  hue: keyof typeof TEXT_ON;
  label: string;
  title: string;
  body: ReactNode;
  tag?: string;
  children: ReactNode;
  md?: keyof typeof MD;
  lg?: keyof typeof LG;
  tall?: boolean;
  className?: string;
}) {
  const tone = TEXT_ON[hue];
  return (
    <article
      className={cx(
        "relative flex flex-col overflow-hidden rounded-[8px]",
        MD[md],
        LG[lg],
        tall && "lg:row-span-2",
        className,
      )}
    >
      <Field
        hue={hue}
        className="flex flex-1 flex-col"
        bodyClassName="flex flex-1 flex-col"
      >
        {tone.scrim && <div aria-hidden className="art-scrim" />}
        <div
          aria-hidden
          className="flex flex-1 items-center justify-center px-4 pt-10 sm:px-10 sm:pt-14"
        >
          {children}
        </div>
        <div className="px-5 pt-8 pb-6 sm:px-8 sm:pb-8">
          <div className="flex items-center justify-between gap-3">
            <p className={cx("eyebrow", tone.soft)}>{label}</p>
            {tag && <span className={cx("m2", tone.soft)}>{tag}</span>}
          </div>
          <h3 className={cx("d3 mt-4 max-w-[22ch]", tone.title)}>{title}</h3>
          <p className={cx("mt-3 max-w-[50ch] small", tone.body)}>{body}</p>
        </div>
      </Field>
    </article>
  );
}

export function Stage({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cx(
        "flex flex-1 items-center justify-center px-2 py-4 sm:px-4",
        className,
      )}
    >
      {children}
    </div>
  );
}
