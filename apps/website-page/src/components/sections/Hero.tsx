import { Button, Label } from "../ui/Primitives";
import { Line, Reveal } from "../ui/Reveal";
import { Plate } from "../ui/Field";
import { SIGN_IN_URL, SIGN_UP_URL } from "../links";
import { HeroChat } from "./HeroChat";

export function Hero() {
  return (
    <section id="top">
      <div className="shell pt-[calc(var(--nav-h)+52px)] pb-[var(--gap-block)] md:pt-[calc(var(--nav-h)+88px)]">
        <div className="mx-auto max-w-[900px] text-center">
          <Reveal>
            <div className="mx-auto flex flex-col items-center">
              <span className="mb-2.5 -translate-y-1 inline-flex items-center select-none rounded-full px-2 py-[1.5px] font-mono text-[8px] font-medium uppercase tracking-[0.1em] leading-none bg-ink text-paper border border-white/15 shadow-[0_1px_2px_rgba(0,0,0,0.15)] [text-box:trim-both_cap_alphabetic]">
                Beta
              </span>
              <div className="flex w-fit items-start gap-2">
                <span className="signal mt-[4px]" />
                <Label className="w-fit">
                  <span className="block whitespace-nowrap text-left">
                    AI support for websites, docs and
                  </span>
                  <span className="block text-center">Shopify stores</span>
                </Label>
              </div>
            </div>
          </Reveal>

          <Reveal delay={80} as="h1" className="display-xl mt-5 md:mt-6">
            <Line>Support AI that</Line>
            <Line i={1}>refuses to guess.</Line>
          </Reveal>

          <Reveal delay={150}>
            <p className="mx-auto mt-8 max-w-[52ch] lead text-ink-70">
              Questo answers your customers on your website, using your own
              pages, help docs and files. Connect Shopify and it can also use
              your store policies and order details. Every answer shows where it
              came from. When it isn&rsquo;t sure, it hands the chat to your team.
            </p>
            <div className="mt-10 flex flex-wrap items-center justify-center gap-2">
              <Button href={SIGN_UP_URL}>Start for free</Button>
              <Button href={SIGN_IN_URL} variant="neutral">
                Log in
              </Button>
            </div>
          </Reveal>
        </div>
      </div>

      <div>
        <Plate hue="clay">
          <div className="plate-pad">
            <HeroChat />
          </div>
        </Plate>
      </div>

      <div className="shell">
        <div className="grid grid-cols-1 gap-y-5 py-9 text-center md:grid-cols-12 md:gap-x-[var(--gutter)] md:py-11 md:text-left">
          <p className="mx-auto max-w-[44ch] copy text-ink md:col-span-5 md:mx-0 md:max-w-none">
            Everything in this example answer was checked before it was sent. The
            waterproof rating came from the store&rsquo;s product guide. The
            stock came live from Shopify.
          </p>
          <p className="mx-auto max-w-[44ch] copy text-ink-70 md:col-span-5 md:col-start-8 md:mx-0 md:max-w-[52ch]">
            Nothing was guessed. Open the steps and the sources to see for
            yourself.
          </p>
        </div>
      </div>
    </section>
  );
}
