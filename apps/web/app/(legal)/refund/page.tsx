import type { Metadata } from 'next';
import Link from 'next/link';
import { LEGAL, TERMS_PATH } from '../../lib/legal';
import { LegalDoc, List, Mail, Section, Strong } from '../LegalDoc';

export const metadata: Metadata = { title: 'Refund Policy · Questo' };

const SECTIONS = [
    { id: 'intro', title: 'Introduction' },
    { id: 'free-plan', title: 'Try our Free plan first' },
    { id: 'no-refunds', title: 'No refunds' },
    { id: 'cancellations', title: 'Easy cancellations' },
    { id: 'exceptions', title: 'Exceptions' },
    { id: 'contact', title: 'We’re here to help' },
];

export default function RefundPage() {
    let n = 0;
    const next = () => ++n;

    return (
        <LegalDoc
            title="Refund Policy"
            intro={(
                <p>
                    We want you to be completely happy with {LEGAL.operator}. This Refund Policy outlines how payments,
                    subscriptions, renewals, and credit top-up packs work across our platform. Please read it carefully before
                    making a purchase. It forms part of our{' '}
                    <Link href={TERMS_PATH} className="font-medium text-[#262626] underline underline-offset-4 transition-colors hover:text-black">
                        Terms of Service
                    </Link>.
                </p>
            )}
            summary={[
                <><Strong>Please try our Free plan first.</Strong> It includes 50 credits every month, up to 10 sources, and 1 Shopify store connection so you can test risk-free before paying.</>,
                <><Strong>All paid payments are final.</Strong> Because AI indexing and model queries consume immediate computing costs, we do not offer refunds on subscriptions, renewals, or credit packs.</>,
                <>You can cancel anytime with 1 click in Billing. Cancelling stops future renewals; you keep access until the end of your billing cycle.</>,
                <>Exceptions are granted only where strictly required by applicable statutory consumer protection law in the jurisdiction where the application is registered.</>,
                <>If you run into any trouble or have questions about your bill, write to us at <Mail /> — we are always glad to help!</>,
            ]}
            sections={SECTIONS}
        >
            <Section id="intro" n={next()} title="Introduction">
                <p>
                    Welcome to Questo! We build AI customer support tools designed to help websites and Shopify stores
                    answer customer questions accurately, using their own documents and live store data without making things up.
                </p>
                <p>
                    This Refund Policy outlines the terms under which subscription fees, renewals, and credit top-up
                    purchases are handled. We believe in clear, friendly, and honest software, so we want you to know exactly
                    what to expect before you spend any money.
                </p>
            </Section>

            <Section id="free-plan" n={next()} title="Try our Free plan first">
                <p>
                    We want you to feel completely confident that Questo is the right assistant for your store before you
                    spend anything.
                </p>
                <p>
                    That is why we provide a generous <Strong>Free plan</Strong> with:
                </p>
                <List
                    items={[
                        '50 answering credits every single month',
                        'Up to 10 knowledge base sources and 10 crawled pages',
                        '1 connected Shopify store and 1 website domain',
                        'Access to live order lookups and cited answers',
                    ]}
                />
                <p className="mt-3">
                    We warmly encourage you to sign up for free, add your documents, test the chat on your site, and try
                    tricky questions first. Make sure Questo fits your workflow before upgrading to a paid tier (Starter,
                    Growth, or Pro).
                </p>
            </Section>

            <Section id="no-refunds" n={next()} title="No refunds">
                <p>
                    Because AI document indexing, search embeddings, and live model answering consume third-party
                    computational and cloud infrastructure resources the moment they are used, all payments made to Questo
                    are final and non-refundable.
                </p>
                <List
                    items={[
                        'This applies to all subscription tiers (Starter at $19/mo, Growth at $29/mo, and Pro at $59/mo), monthly renewals, one-time credit top-up packs, and add-ons.',
                        'Payments are non-refundable regardless of how many credits you have used, your indexing usage, your reason for requesting a refund, or when the request is made.',
                        'Monthly plan credits renew on the 1st of each UTC month and do not roll over to subsequent months. Unused credits are not redeemable for cash or refunds upon tier changes or cancellation.',
                    ]}
                />
            </Section>

            <Section id="cancellations" n={next()} title="Easy cancellations">
                <p>
                    You are always in complete control of your account. You can cancel your subscription at any time with a
                    single click in the Billing section of your Questo dashboard. There are no cancellation fees, no sales
                    calls, and no obstacles.
                </p>
                <List
                    items={[
                        'Cancelling stops future automated monthly billing charges immediately.',
                        'You keep full access to your plan features, connected store, and remaining credits until the end of your current active billing cycle.',
                        'Cancellation does not entitle you to a refund or prorated credit for the current or any prior billing period.',
                    ]}
                />
            </Section>

            <Section id="exceptions" n={next()} title="Exceptions">
                <p>
                    Exceptions to this policy may only be granted where strictly required by applicable mandatory consumer
                    protection laws in the jurisdiction where the application is registered that cannot be lawfully waived
                    or excluded by contract.
                </p>
            </Section>

            <Section id="contact" n={next()} title="We’re here to help">
                <p>
                    If something didn’t work as expected, if you hit a technical hiccup, or if you simply have questions
                    about your plan, please reach out to us. We are real people who care about your store’s support experience
                    and we are happy to assist.
                </p>
                <p className="mt-2 font-mono text-[14px]">
                    <Mail />
                </p>
            </Section>
        </LegalDoc>
    );
}
