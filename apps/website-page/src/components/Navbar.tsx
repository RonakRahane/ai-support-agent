"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Button, Roll, cx } from "./ui/Primitives";
import { Logo } from "./ui/Logo";
import { SIGN_IN_URL, SIGN_UP_URL } from "./links";
import { BRAND } from "../lib/brand";

const LINKS = [
  { label: "Features", href: "#evidence" },
  { label: "How it learns", href: "#learning" },
  { label: "Setup", href: "#gate" },
  { label: "Pricing", href: "/pricing" },
  { label: "FAQ", href: "#faq" },
];

export function Navbar() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState<string | null>(null);

  useEffect(() => {
    const nodes = LINKS.filter((l) => l.href.startsWith("#")).map((l) =>
      document.getElementById(l.href.slice(1))
    )
      .filter((n): n is HTMLElement => !!n);
    if (!nodes.length) return;

    const io = new IntersectionObserver(
      (entries) => {
        const seen = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (seen[0]) setActive("#" + seen[0].target.id);
      },
      { rootMargin: "-45% 0px -50% 0px" }
    );
    nodes.forEach((n) => io.observe(n));
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [open]);

  return (
    <header className="nav-bar fixed inset-x-0 top-0 z-50">
      <nav
        className={cx(
          "shell grid h-[var(--nav-h)] grid-cols-[1fr_auto_1fr] items-center gap-6"
        )}
      >
        <a href={pathname === "/pricing" ? "/" : "#top"} aria-label={`${BRAND}, home`} className="shrink-0 justify-self-start">
          <Logo />
        </a>

        <ul className="hidden items-center justify-center gap-10 lg:flex">
          {LINKS.map((l) => (
            <li key={l.href}>
              <a
                href={pathname === "/pricing" && l.href.startsWith("#") ? `/${l.href}` : l.href}
                aria-current={active === l.href ? "true" : undefined}
                className="nav-item eyebrow"
              >
                <Roll>{l.label}</Roll>
              </a>
            </li>
          ))}
        </ul>

        <div className="hidden items-center justify-end gap-6 lg:flex">
          <a href={SIGN_IN_URL} className="nav-item eyebrow">
            <Roll>Log in</Roll>
          </a>
          <Button href={SIGN_UP_URL} size="sm">
            Start for free
          </Button>
        </div>

        <button
          type="button"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className="col-start-3 grid h-10 w-10 place-items-center justify-self-end rounded-full transition-colors duration-200 hover:bg-[rgba(38,38,38,0.06)] lg:hidden"
        >
          <span className="relative block h-[9px] w-[16px]">
            <span
              className={cx(
                "absolute left-0 block h-px w-full bg-ink transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
                open ? "top-1 rotate-45" : "top-0"
              )}
            />
            <span
              className={cx(
                "absolute bottom-0 left-0 block h-px w-full bg-ink transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
                open ? "-translate-y-1 -rotate-45" : ""
              )}
            />
          </span>
        </button>
      </nav>

      <div
        className={cx(
          "overflow-hidden border-t border-[color:var(--color-line)] bg-paper transition-[max-height,opacity] duration-400 ease-[cubic-bezier(0.22,1,0.36,1)] lg:hidden",
          open ? "max-h-[80vh] opacity-100" : "max-h-0 opacity-0"
        )}
      >
        <ul className="shell flex flex-col pt-2 pb-1">
          {LINKS.map((l) => (
            <li
              key={l.label}
              className="border-b border-[color:var(--color-line)] last:border-0"
            >
              <a
                href={pathname === "/pricing" && l.href.startsWith("#") ? `/${l.href}` : l.href}
                onClick={() => setOpen(false)}
                className="flex items-center justify-between py-4 lead text-ink"
              >
                {l.label}
                <span aria-hidden className="label-mark text-ink-28" />
              </a>
            </li>
          ))}
        </ul>
        <div className="shell flex items-center gap-2 pt-5 pb-7">
          <Button href={SIGN_IN_URL} variant="neutral" className="flex-1">
            Log in
          </Button>
          <Button href={SIGN_UP_URL} className="flex-1">
            Start for free
          </Button>
        </div>
      </div>
    </header>
  );
}
