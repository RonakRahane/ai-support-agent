import Image from "next/image";
import type { ReactNode } from "react";
import { cx } from "./Primitives";

const GRADIENT: Partial<Record<string, { src: string; flip?: boolean }>> = {
  iris: { src: "/gradient-2.png" },
  "iris-2": { src: "/gradient-1.avif" },
  clay: { src: "/gradient-3.png" },
  mist: { src: "/gradient-3.png", flip: true },
  moss: { src: "/gradient-1.avif" },
};

type Hue =
  | "iris"
  | "iris-2"
  | "clay"
  | "ember"
  | "mist"
  | "dusk"
  | "night"
  | "slate"
  | "moss";

const STREAKS: Record<Hue, { c: string; s: string }[]> = {
  iris: [
    { c: "rgba(232,238,252,0.85)", s: "top:-6%;left:-14%;width:78%;height:34%;transform:rotate(-14deg)" },
    { c: "rgba(150,206,214,0.55)", s: "top:22%;right:-18%;width:66%;height:22%;transform:rotate(-8deg)" },
    { c: "rgba(96,104,168,0.55)", s: "bottom:-12%;left:8%;width:84%;height:30%;transform:rotate(-11deg)" },
    { c: "rgba(214,206,240,0.5)", s: "top:52%;left:-10%;width:52%;height:16%;transform:rotate(-16deg)" },
  ],
  "iris-2": [
    { c: "rgba(242,245,252,0.85)", s: "top:-8%;right:-12%;width:76%;height:32%;transform:rotate(12deg)" },
    { c: "rgba(214,220,238,0.6)", s: "top:26%;left:-16%;width:64%;height:22%;transform:rotate(7deg)" },
    { c: "rgba(120,130,172,0.42)", s: "bottom:-10%;right:4%;width:82%;height:28%;transform:rotate(10deg)" },
    { c: "rgba(226,228,244,0.45)", s: "top:56%;right:-8%;width:50%;height:16%;transform:rotate(14deg)" },
  ],
  clay: [
    { c: "rgba(255,248,238,0.9)", s: "top:-8%;left:-12%;width:76%;height:34%;transform:rotate(-12deg)" },
    { c: "rgba(246,214,182,0.6)", s: "top:24%;right:-16%;width:66%;height:22%;transform:rotate(-7deg)" },
    { c: "rgba(168,110,62,0.42)", s: "bottom:-12%;left:10%;width:82%;height:28%;transform:rotate(-10deg)" },
    { c: "rgba(238,224,244,0.4)", s: "top:54%;left:-8%;width:48%;height:15%;transform:rotate(-15deg)" },
  ],
  ember: [
    { c: "rgba(255,244,224,0.9)", s: "top:-10%;left:-10%;width:74%;height:34%;transform:rotate(-11deg)" },
    { c: "rgba(250,206,150,0.62)", s: "top:22%;right:-14%;width:68%;height:24%;transform:rotate(-6deg)" },
    { c: "rgba(186,80,20,0.45)", s: "bottom:-14%;left:12%;width:84%;height:30%;transform:rotate(-9deg)" },
    { c: "rgba(255,226,192,0.5)", s: "top:58%;left:-6%;width:46%;height:14%;transform:rotate(-14deg)" },
  ],
  dusk: [
    { c: "rgba(226,131,63,0.34)", s: "top:-12%;right:-8%;width:60%;height:24%;transform:rotate(-9deg)" },
    { c: "rgba(122,132,186,0.22)", s: "bottom:-8%;left:-10%;width:62%;height:22%;transform:rotate(-7deg)" },
  ],
  mist: [
    { c: "rgba(255,255,255,0.9)", s: "top:-8%;right:-12%;width:74%;height:30%;transform:rotate(11deg)" },
    { c: "rgba(216,224,242,0.55)", s: "top:24%;left:-16%;width:64%;height:22%;transform:rotate(6deg)" },
    { c: "rgba(232,216,200,0.5)", s: "bottom:-10%;right:2%;width:78%;height:26%;transform:rotate(9deg)" },
    { c: "rgba(226,214,232,0.42)", s: "top:56%;left:-8%;width:48%;height:15%;transform:rotate(13deg)" },
  ],
  slate: [
    { c: "rgba(184,200,210,0.5)", s: "top:4%;right:-14%;width:72%;height:26%;transform:rotate(-32deg)" },
    { c: "rgba(126,150,170,0.45)", s: "top:34%;left:-16%;width:70%;height:20%;transform:rotate(-28deg)" },
    { c: "rgba(96,98,150,0.35)", s: "top:58%;left:4%;width:60%;height:18%;transform:rotate(-24deg)" },
    { c: "rgba(16,12,24,0.5)", s: "bottom:-10%;right:-8%;width:76%;height:34%;transform:rotate(-26deg)" },
  ],
  moss: [
    { c: "rgba(236,240,222,0.55)", s: "top:-8%;left:-12%;width:74%;height:30%;transform:rotate(-12deg)" },
    { c: "rgba(196,210,176,0.38)", s: "top:26%;right:-16%;width:62%;height:20%;transform:rotate(-7deg)" },
    { c: "rgba(120,146,108,0.3)", s: "bottom:-10%;left:6%;width:80%;height:28%;transform:rotate(-10deg)" },
  ],
  night: [
    { c: "rgba(138,150,214,0.34)", s: "top:-14%;right:-10%;width:66%;height:26%;transform:rotate(-9deg)" },
    { c: "rgba(96,112,178,0.24)", s: "top:34%;left:-14%;width:58%;height:20%;transform:rotate(-6deg)" },
    { c: "rgba(226,131,63,0.2)", s: "bottom:-10%;left:-6%;width:58%;height:22%;transform:rotate(-8deg)" },
  ],
};

export function Field({
  hue,
  children,
  className,
  rounded,
  ring,
  fig,
  caption,
  bodyClassName,
}: {
  hue: Hue;
  children: ReactNode;
  className?: string;
  rounded?: boolean;
  ring?: boolean;
  fig?: string;
  caption?: string;
  bodyClassName?: string;
}) {
  const art = GRADIENT[hue];
  const onDark = hue === "dusk" || hue === "night" || hue === "slate" || !!art;
  return (
    <div
      className={cx(
        "field grain",
        `field-${hue}`,
        onDark && "grain-dark",
        rounded && "plate",
        className
      )}
    >
      {art && (
        <Image
          src={art.src}
          alt=""
          fill
          sizes="100vw"
          className={cx(
            "pointer-events-none z-0 object-cover",
            art.flip && "scale-x-[-1]"
          )}
        />
      )}
      <div
        className={cx("streaks", onDark && "opacity-70")}
        aria-hidden
      >
        {STREAKS[hue].map((st, i) => (
          <span
            key={i}
            style={{
              background: st.c,
              ...styleFromString(st.s),
            }}
          />
        ))}
      </div>
      {fig && (
        <div
          className={cx(
            "pointer-events-none absolute inset-x-0 top-0 z-[5] flex items-center justify-between gap-6 px-5 py-5 md:px-8",
            onDark ? "text-white/35" : "text-ink/38"
          )}
        >
          <span className="figcap">Fig. {fig}</span>
          {caption && <span className="figcap text-right">{caption}</span>}
        </div>
      )}
      {ring && (
        <span
          aria-hidden
          className={cx("plate-ring", onDark && "plate-ring-dark")}
        />
      )}
      <div className={cx("relative z-[4]", bodyClassName)}>{children}</div>
    </div>
  );
}

export function Plate({
  hue,
  children,
  className,
  fig,
  caption,
}: {
  hue: Hue;
  children: ReactNode;
  className?: string;
  fig?: string;
  caption?: string;
}) {
  return (
    <div className="shell">
      <Field
        hue={hue}
        fig={fig}
        caption={caption}
        rounded
        ring
        className={cx("plate-lift plate-bleed", className)}
      >
        {children}
      </Field>
    </div>
  );
}

function styleFromString(s: string): React.CSSProperties {
  const out: Record<string, string> = {};
  for (const pair of s.split(";")) {
    const [k, v] = pair.split(":");
    if (!k || !v) continue;
    out[k.trim().replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = v.trim();
  }
  return out as React.CSSProperties;
}
