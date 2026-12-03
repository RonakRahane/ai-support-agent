export type Plan = {
  name: string;
  tag?: string;
  price: string;
  credits: string;
  stores: string;
  items: string[];
  cta: string;
  featured: boolean;
};

export const PLANS: Plan[] = [
  {
    name: "Free",
    price: "$0",
    credits: "50 credits a month",
    stores: "1 Shopify store",
    items: [
      "1 agent",
      "10 sources",
      "5 MB of storage",
      "10 website pages",
      "1 website",
      "Answer details kept 7 days",
      "“Powered by Questo” on the chat",
    ],
    cta: "Start free",
    featured: false,
  },
  {
    name: "Starter",
    price: "$19",
    credits: "1,500 credits a month",
    stores: "1 Shopify store",
    items: [
      "1 agent",
      "100 sources",
      "15 MB of storage",
      "100 website pages",
      "2 websites",
      "Answer details kept 30 days",
      "Learns from your team",
      "“Powered by Questo” on the chat",
    ],
    cta: "Choose Starter",
    featured: false,
  },
  {
    name: "Growth",
    tag: "Best value",
    price: "$29",
    credits: "2,500 credits a month",
    stores: "2 Shopify stores",
    items: [
      "3 agents",
      "500 sources",
      "25 MB of storage",
      "200 website pages",
      "5 websites",
      "Answer details kept 60 days",
      "Learns from your team",
      "“Powered by Questo” on the chat",
    ],
    cta: "Choose Growth",
    featured: true,
  },
  {
    name: "Pro",
    price: "$59",
    credits: "5,000 credits a month",
    stores: "5 Shopify stores",
    items: [
      "5 agents",
      "2,000 sources",
      "50 MB of storage",
      "500 website pages",
      "10 websites",
      "Answer details kept 90 days",
      "Learns from your team",
      "No “Powered by Questo” branding",
    ],
    cta: "Choose Pro",
    featured: false,
  },
];
