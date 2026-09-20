import { Boundary, SectionRules } from "../ui/Grid";
import { ArtCard, BentoCard, BentoGrid, Stage } from "./Bento";
import { GapsArt, MemoryArt, QualityArt, TestingArt } from "./learningArt";
import { LoopRingArt } from "./LoopRingArt";
import { SectionHead } from "./SectionHead";

export function LearningBento() {
  return (
    <section id="learning" className="relative isolate section-open">
      <SectionRules />
      <Boundary />
      <div className="shell pt-[var(--gap-block)]">
        <SectionHead
          label="How it learns"
          first="Every chat your team solves"
          second="teaches it something."
          lead="When your team answers a chat Questo handed over, Questo turns the reply into an answer it can reuse. You approve it, it is tested first, and the next customer who asks gets the answer straight away."
        />

        <BentoGrid className="block-t">
          <ArtCard
            hue="clay"
            label="Learning loop"
            tag="Starter, Growth and Pro"
            title="Turns your team’s replies into answers"
            body="Questo learns from the people who know your business best. When your team answers a chat, click Learn this: it tests the new answer on past questions and goes live only if it passes. You can undo it any time."
            md={6}
            lg={7}
          >
            <LoopRingArt />
          </ArtCard>

          <BentoCard
            label="Memory"
            title="Remembers what matters"
            body="Write things down once — opening hours, gift wrap prices, how you like to sound. Questo looks them up when they matter, and remembers what a customer told it earlier in the chat."
            md={6}
            lg={5}
          >
            <Stage>
              <MemoryArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Knowledge gaps"
            title="Shows you what’s missing"
            body="Questions it couldn’t answer are grouped together, so you see what’s missing and how many people asked. Add the answer and Questo asks the question again to make sure it’s fixed."
            md={6}
            lg={4}
          >
            <Stage>
              <GapsArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Testing"
            title="Try it before your customers do"
            body="Chat with it in your dashboard and see each step it took, the sources it used and how sure it was. Test chats don’t count in your numbers."
            md={3}
            lg={4}
          >
            <Stage>
              <TestingArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Quality"
            title="Keeps checking its work"
            body="Every night it re-checks what it learned against your documents. Anything that needs a look, or a fix that didn’t work, is marked for you."
            md={3}
            lg={4}
          >
            <Stage>
              <QualityArt />
            </Stage>
          </BentoCard>
        </BentoGrid>

        <p className="mt-5 micro text-ink-70">
          Illustrations show an example store.
        </p>
      </div>
    </section>
  );
}
