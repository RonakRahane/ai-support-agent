import type { Metadata } from "next";
import { Economics } from "@/components/sections/Economics";
import { Footer } from "@/components/sections/Footer";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Pricing | Questo",
  description:
    "Compare Questo plans, monthly credits, Shopify stores and included features.",
  alternates: { canonical: "/pricing" },
};

export default function PricingPage() {
  return (
    <>
      <Navbar />
      <main id="main" className="reveal-page min-h-screen">
        <Economics />
      </main>
      <Footer />
    </>
  );
}
