// The navbar and footer are left out because their links only work on the home page.

import Link from "next/link";
import { Button } from "@/components/ui/Primitives";
import { Logo } from "@/components/ui/Logo";
import { Boundary } from "@/components/ui/Grid";
import { CustomerBubble, Icon, ReplyBubble } from "@/components/bento/pieces";
import { SIGN_UP_URL } from "@/components/links";
import { BRAND } from "@/lib/brand";

const EXISTING = [
  { label: "Home", href: "/" },
  { label: "How it learns", href: "/#learning" },
  { label: "Pricing", href: "/#pricing" },
  { label: "Questions", href: "/#faq" },
];

export default function NotFound() {
  return (
    <div className="flex min-h-[100dvh] flex-col">
      <header className="shell flex h-[var(--nav-h)] items-center justify-between gap-6">
        <Link href="/" aria-label={`${BRAND}, home`}>
          <Logo />
        </Link>
        <Button href={SIGN_UP_URL} size="sm">
          Start for free
        </Button>
      </header>
      <Boundary />

      <main
        id="main"
        className="shell flex flex-1 flex-col items-center justify-center py-20 text-center md:py-28"
      >
        <p className="figcap text-ink-55">Error 404</p>
        <h1 className="d1 mt-6 max-w-[18ch]">
          This page doesn&rsquo;t exist.{" "}
          <span className="quiet">We won&rsquo;t guess where it went.</span>
        </h1>

        <div className="mt-12 flex w-full max-w-[460px] flex-col gap-3 text-left">
          <CustomerBubble>Where did this page go?</CustomerBubble>
          <ReplyBubble lifted>
            <p>
              I couldn&rsquo;t find anything about that, and I&rsquo;d rather
              not guess. These pages do exist:
            </p>
            <nav aria-label="Pages that exist" className="mt-3 flex flex-wrap gap-1.5">
              {EXISTING.map((p) => (
                <Link
                  key={p.href}
                  href={p.href}
                  className="inline-flex items-center gap-1.5 rounded-[6px] bg-cite-tint px-2 py-[3px] text-[12px] text-cite transition-colors hover:bg-[#dcdeec]"
                >
                  <Icon name="link" className="h-[11px] w-[11px]" />
                  {p.label}
                </Link>
              ))}
            </nav>
          </ReplyBubble>
        </div>

        <div className="mt-12 flex flex-wrap items-center justify-center gap-2">
          <Button href="/">Back to home</Button>
          <Button href={SIGN_UP_URL} variant="neutral">
            Start for free
          </Button>
        </div>
      </main>
    </div>
  );
}
