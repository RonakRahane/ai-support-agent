import { Boundary, SectionRules } from "../ui/Grid";
import { ArtCard, BentoCard, BentoGrid, Stage } from "./Bento";
import { ChatArt } from "./ChatArt";
import { ChecksArt, DesignArt, OrderArt, SourcesArt } from "./featuresArt";
import { KnowledgeOrbArt } from "./KnowledgeOrbArt";
import { SectionHead } from "./SectionHead";

// id "evidence" keeps the footer's "Grounding" link working.
export function FeaturesBento() {
  return (
    <section id="evidence" className="relative isolate section-open">
      <SectionRules />
      <Boundary />
      <div className="shell pt-[var(--gap-block)]">
        <SectionHead
          label="What it does"
          first="Answers from your docs."
          second="Shows its sources."
          lead="Where’s my order? Can I return this? How do I reset my password? Questo answers the questions customers ask most, using what your business really says — and stops when it can’t be sure."
        />

        <BentoGrid className="block-t">
          <ArtCard
            hue="moss"
            label="Answers"
            title="Real answers, day and night"
            body="Customers ask in their own words, at any hour. Questo replies right there on your website, using your pages, your files and, on Shopify, their order — and lists the sources under every answer."
            md={6}
            lg={7}
            tall
          >
            <ChatArt />
          </ArtCard>

          <BentoCard
            label="Orders"
            title="Knows where every order is"
            body="Connect Shopify and Questo can check an order’s status, tracking and items, or whether a product is in stock. It only reads. It can’t refund, cancel or change anything."
            md={3}
            lg={5}
          >
            <Stage>
              <OrderArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Sources"
            title="Shows where each answer came from"
            body="Every answer lists its sources, with a link when there is one, so customers can trust it and you can check it."
            md={3}
            lg={5}
          >
            <Stage>
              <SourcesArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Checks"
            title="Checked before it’s sent"
            body="Every answer goes through seven checks before a customer sees it. If one fails, the answer is held back and the customer is offered a person. You choose how careful it should be."
            md={3}
            lg={4}
          >
            <Stage>
              <ChecksArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Your knowledge"
            title="Learns from what you already have"
            body="Add your whole website or single pages, upload PDF or text files, or paste text. Connect Shopify and your store policies come in on their own."
            md={3}
            lg={4}
          >
            <Stage>
              <KnowledgeOrbArt />
            </Stage>
          </BentoCard>

          <BentoCard
            label="Design"
            title="Looks like your brand"
            body="A chat bubble or a search bar, light or dark, solid or liquid glass, your colors and 15 launcher styles. Publish when you’re ready and roll back any time."
            md={6}
            lg={4}
          >
            <Stage>
              <DesignArt />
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
