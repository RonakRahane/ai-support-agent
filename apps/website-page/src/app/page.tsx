import { Intro } from "@/components/Intro";
import { SmoothScroll } from "@/components/SmoothScroll";
import { Navbar } from "@/components/Navbar";
import { Hero } from "@/components/sections/Hero";
import { Coverage } from "@/components/sections/Coverage";
import { FeaturesBento } from "@/components/bento/FeaturesBento";
import { LearningBento } from "@/components/bento/LearningBento";
import { Interlude } from "@/components/sections/Interlude";
import { Handoff } from "@/components/sections/Handoff";
import { Traces } from "@/components/sections/Traces";
import { Setup } from "@/components/sections/Setup";
import { Economics } from "@/components/sections/Economics";
import { Faq } from "@/components/sections/Faq";
import { Cta } from "@/components/sections/Cta";
import { Footer } from "@/components/sections/Footer";
import { StructuredData } from "@/components/StructuredData";

export default function Page() {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[60] focus:rounded-[6px] focus:bg-ink focus:px-3 focus:py-2 focus:text-[13px] focus:text-paper"
      >
        Skip to content
      </a>

      <Intro />
      <Navbar />

      <div className="reveal-page">
        <main id="main">
          <Hero />
          <Coverage />
          <FeaturesBento />

          <Interlude />
          <Handoff />
          <LearningBento />
          <Traces />
          <Setup />

          <Economics compactMobile />
          <Faq />
          <Cta orb="hero" />
        </main>
      </div>

      <Footer />
      <SmoothScroll />
      <StructuredData />
    </>
  );
}
