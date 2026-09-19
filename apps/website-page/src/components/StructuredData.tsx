// "<" is escaped so the JSON cannot close the script tag.

import { BRAND } from "../lib/brand";
import { DEFINITION, SITE_URL } from "../lib/site";
import { PLANS } from "./sections/economicsData";
import { FAQ_ITEMS } from "./sections/faqItems";

function data() {
  const app = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: BRAND,
    description: DEFINITION,
    applicationCategory: "BusinessApplication",
    operatingSystem: "Web",
    ...(SITE_URL ? { url: SITE_URL } : {}),
    offers: PLANS.map((p) => {
      const price = Number(p.price.replace(/[^0-9.]/g, "")).toFixed(2);
      return {
        "@type": "Offer",
        name: p.name,
        price,
        priceCurrency: "USD",
        description: [p.credits, p.stores, ...p.items].join(" · "),
        priceSpecification: {
          "@type": "UnitPriceSpecification",
          price,
          priceCurrency: "USD",
          unitText: "MONTH",
        },
      };
    }),
  };

  const faq = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: FAQ_ITEMS.map(({ q, a }) => ({
      "@type": "Question",
      name: q,
      acceptedAnswer: { "@type": "Answer", text: a },
    })),
  };

  return [app, faq];
}

export function StructuredData() {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{
        __html: JSON.stringify(data()).replace(/</g, "\\u003c"),
      }}
    />
  );
}
