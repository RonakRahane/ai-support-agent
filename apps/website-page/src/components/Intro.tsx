"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { INTRO_KEY } from "./introKey";
import { BRAND } from "../lib/brand";

const HOLD = 300;
// Must match the .intro translate transition in the stylesheet.
const LIFT = 820;
const RELEASE = 300;

const subscribe = () => () => {};

function useSkip() {
  return useSyncExternalStore(subscribe, shouldSkip, () => false);
}

function shouldSkip() {
  return (
    document.documentElement.dataset.intro === "seen" ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

export function Intro() {
  const skip = useSkip();
  const [phase, setPhase] = useState<"in" | "out" | "gone">("in");

  const name = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    // Check the document too: the hydration pass has the server's answer, which would replay the intro.
    if (skip || shouldSkip()) return;

    const root = document.documentElement;
    root.classList.add("intro-hold");
    root.dataset.intro = "playing";
    try {
      sessionStorage.setItem(INTRO_KEY, "1");
    } catch {
      // Storage blocked: the intro plays on every visit.
    }

    const timers: number[] = [];
    let cancelled = false;

    const finish = () => {
      setPhase("gone");
      delete root.dataset.intro;
      window.dispatchEvent(new Event("qwesto:intro-done"));
    };

    // Wait on the name's animations: paint timing is sometimes not recorded yet at hydration.
    const anims = name.current?.getAnimations?.() ?? [];
    const done = anims.length
      ? Promise.all(anims.map((a) => a.finished.catch(() => undefined)))
      : Promise.resolve([]);

    done.then(() => {
      if (cancelled) return;
      timers.push(
        window.setTimeout(() => {
          setPhase("out");
          timers.push(
            window.setTimeout(() => root.classList.remove("intro-hold"), RELEASE),
            window.setTimeout(finish, LIFT)
          );
        }, HOLD)
      );
    });

    return () => {
      cancelled = true;
      timers.forEach((t) => window.clearTimeout(t));
      root.classList.remove("intro-hold");
      if (root.dataset.intro === "playing") delete root.dataset.intro;
    };
  }, [skip]);

  if (skip || phase === "gone") return null;

  return (
    <div
      className={`intro ${phase === "out" ? "is-out" : ""}`}
      role="presentation"
      aria-hidden
    >
      <div className="intro-mark">
        <span ref={name} className="intro-name">
          {BRAND}
        </span>
      </div>
    </div>
  );
}
