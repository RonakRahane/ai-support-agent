// Facts about plans, credits, deletion and data must match the code;
// bump TERMS_VERSION when this changes materially.

import type { Metadata } from 'next';
import Link from 'next/link';
import { LEGAL, PRIVACY_PATH } from '../../lib/legal';
import { LegalDoc, List, Mail, Section, Strong, Sub } from '../LegalDoc';

export const metadata: Metadata = { title: 'Terms of Service · Questo' };

const SECTIONS = [
    { id: 'agreement', title: 'Agreeing to these terms' },
    { id: 'service', title: 'The service' },
    { id: 'account', title: 'Your account' },
    { id: 'billing', title: 'Plans, credits and payment' },
    { id: 'content', title: 'Your content and your customers’ data' },
    { id: 'ai', title: 'AI answers' },
    { id: 'use', title: 'Acceptable use' },
    { id: 'third-party', title: 'Shopify and other services' },
    { id: 'security', title: 'Security and data breaches' },
    { id: 'responsibility', title: 'Your responsibility and indemnity' },
    { id: 'warranty', title: 'No warranty' },
    { id: 'liability', title: 'Limitation of liability' },
    { id: 'ending', title: 'Suspension, deletion and closing your account' },
    { id: 'changes', title: 'Changes' },
    { id: 'law', title: 'Governing law and disputes' },
    { id: 'general', title: 'General' },
    { id: 'contact', title: 'Contact' },
];

const privacyLink = (label: string, hash = '') => (
    <Link href={`${PRIVACY_PATH}${hash}`} className="font-medium text-[#262626] underline underline-offset-4 transition-colors hover:text-black">{label}</Link>
);

export default function TermsPage() {
    let n = 0;
    const next = () => ++n;

    return (
        <LegalDoc
            title="Terms of Service"
            intro={(
                <p>
                    These Terms of Service (“Terms”) are an agreement between you and {LEGAL.operator} (“Questo”, “we”, “us”),
                    the operator of the Questo customer-support assistant for websites and online stores, its dashboard and its
                    chat widget (together, the “Service”). In these Terms, “Questo”, “we” and “us” include the person who owns,
                    runs and develops the Service. Please read them together with our {privacyLink('Privacy Policy')}.
                </p>
            )}
            summary={[
                <><Strong>By creating an account, you confirm that you have read and accepted these Terms</Strong> and the Privacy Policy.</>,
                <>You own your content and your customers’ data. We use it only to run the Service for you, and we never sell it.</>,
                <>AI answers can be wrong. <Strong>You are responsible</Strong> for how you set up your agent, for what it tells your customers and for your use of the Service.</>,
                <><Strong>Questo, and the person who owns and develops it, is not responsible for any loss you suffer or for your liabilities</Strong>, to the fullest extent the law allows. You use the Service at your own risk.</>,
                <>We work hard to keep data safe, but no system is perfectly secure.</>,
                <>You can delete your data at any time; it is deleted immediately.</>,
            ]}
            sections={SECTIONS}
        >
            <Section id="agreement" n={next()} title="Agreeing to these terms">
                <p>
                    <Strong>
                        By creating an account, you confirm that you have read, understood and accepted these Terms and the
                        Privacy Policy, and you agree to be bound by them.
                    </Strong>{' '}
                    This applies however you sign up, including with Google or Apple, and no separate signature is needed.
                    Ticking the box at sign-up and using the Service also mean you accept them. Read the{' '}
                    {privacyLink('Privacy Policy')} too. If you do not agree, do not create an account or use the Service.
                </p>
                <p>
                    You must be at least 18 years old. If you use Questo for a business, you confirm that you are allowed to
                    accept these Terms on its behalf, and “you” includes that business.
                </p>
            </Section>

            <Section id="service" n={next()} title="The service">
                <p>
                    Questo lets you create AI support agents that answer your customers from the knowledge you give them, hand
                    conversations to your team when they cannot help, and learn from your team’s replies. We grant you a
                    personal, non-exclusive, non-transferable right to use the Service for your own business while these Terms
                    apply.
                </p>
                <p>
                    Questo is currently in <Strong>beta</Strong>. Features may change, be added or be removed, and the Service
                    may sometimes be unavailable while we improve it.
                </p>
            </Section>

            <Section id="account" n={next()} title="Your account">
                <List
                    items={[
                        'Give accurate information when you sign up and keep it up to date.',
                        'Keep your password and sign-in methods safe. You are responsible for everything that happens under your account, including the actions of team members you give access to.',
                        <>Tell us straight away at <Mail /> if you think someone has used your account without permission.</>,
                        'Do not create accounts by automated means or pretend to be someone else.',
                    ]}
                />
            </Section>

            <Section id="billing" n={next()} title="Plans, credits and payment">
                <List
                    items={[
                        'Questo has a free plan and paid monthly plans. Each plan includes a number of credits that renew on the 1st of every month (UTC). Answers and adding knowledge (reading web pages and indexing content) use credits, as shown in the dashboard before you spend them.',
                        'Unused plan credits do not carry over to the next month. Credits you buy as a top-up do not expire when the month renews.',
                        'Payments are processed by our payment provider, Polar, under its own terms. Subscriptions renew automatically each month until you cancel.',
                        'You can cancel at any time from Billing. Cancellation stops the next renewal; you keep your plan until the end of the period you have paid for.',
                        'Fees are non-refundable except where the law requires otherwise. Prices exclude taxes unless stated.',
                        'We may change prices or plan contents. We will tell you at least 30 days before a price change affects you, and you can cancel before it does.',
                        'When credits run out, the agent stops answering until they renew or you top up.',
                    ]}
                />
            </Section>

            <Section id="content" n={next()} title="Your content and your customers’ data">
                <p>
                    You keep all rights to the content you add to Questo (files, web pages, text, answers and settings) and to
                    your customers’ conversations (“Your Data”). You give us permission to store, process and display Your Data
                    only as needed to provide and secure the Service for you. We do not sell Your Data or use it to train AI
                    models for anyone else.
                </p>
                <p>
                    For your customers’ personal data, you are the data controller and we process it on your instructions.
                    You are responsible for:
                </p>
                <List
                    items={[
                        'having the right to upload and use everything you add to Questo;',
                        'telling your customers how their data is used (for example in your privacy policy) and having a lawful basis, including any consent required, to process it;',
                        'not adding sensitive data the Service does not need, such as card numbers, passwords, health information or government ID numbers;',
                        'complying with the data protection laws that apply to you and your customers, including the GDPR where relevant.',
                    ]}
                />
            </Section>

            <Section id="ai" n={next()} title="AI answers">
                <p>
                    Questo uses AI models to write answers. It checks answers against your sources and hands a conversation to
                    your team when it is not sure, but AI can still be wrong, incomplete or out of date.
                </p>
                <List
                    items={[
                        'You are responsible for the knowledge, instructions and settings you give your agent, and for testing it before you put it in front of customers.',
                        'You are responsible for what your agent tells your customers and for any decision you or they make based on it.',
                        'Questo is a tool to help your team, not a replacement for human judgement. Do not use it for advice where a wrong answer could cause serious harm, such as medical, legal or financial advice.',
                        'We are not liable for errors in AI-generated answers, or for any loss or claim that results from them.',
                    ]}
                />
            </Section>

            <Section id="use" n={next()} title="Acceptable use">
                <p>You must not use the Service to:</p>
                <List
                    items={[
                        'break any law, or infringe anyone’s intellectual property, privacy or other rights;',
                        'send spam, or harass, threaten, deceive or harm anyone;',
                        'upload unlawful, abusive or harmful content, or malware;',
                        'try to break into, overload, probe or disrupt the Service, its security or other accounts;',
                        'copy, resell or reverse engineer the Service, or use it to build a competing product;',
                        'get around credit limits, usage limits or safety checks.',
                    ]}
                />
                <p>We may remove content or suspend accounts that break these rules.</p>
            </Section>

            <Section id="third-party" n={next()} title="Shopify and other services">
                <p>
                    If you connect Shopify, Questo gets read-only access to your orders, products, customers and store policies,
                    and cannot change anything in your store. Your use of Shopify, Polar and any other third-party service is
                    governed by their own terms. We are not responsible for their availability, their actions or their content.
                </p>
            </Section>

            <Section id="security" n={next()} title="Security and data breaches">
                <p>
                    We protect the Service and Your Data with reasonable technical and organisational measures, described in the{' '}
                    {privacyLink('Privacy Policy', '#security')}, and we take security seriously. However, no system connected to
                    the internet can be completely secure.
                </p>
                <p>
                    <Strong>
                        To the fullest extent the law allows, we are not responsible for any loss or damage caused by hacking,
                        malware or other unauthorised access by third parties that happens despite those measures,
                    </Strong>{' '}
                    or by unauthorised access that results from your own account, devices or passwords being compromised. If a
                    breach affects your personal data, we will tell you without undue delay and meet our legal duties to notify
                    authorities. Nothing in this section limits any responsibility that the law does not allow us to limit.
                </p>
            </Section>

            <Section id="responsibility" n={next()} title="Your responsibility and indemnity">
                <p>
                    <Strong>You take full responsibility for your use of the Service</Strong>, for Your Data, for your agent’s
                    setup and answers, and for your dealings with your customers. Questo, and the person who owns and develops
                    it, is not responsible for your obligations or liabilities to your customers or to anyone else.
                </p>
                <p>
                    You agree to defend and compensate (“indemnify”) Questo against any claim, loss, damage, fine or cost
                    (including reasonable legal fees) arising from: your use of the Service; Your Data; a breach of these Terms
                    or of any law by you or your team; or a claim by one of your customers or any other third party connected
                    with your use of the Service.
                </p>
            </Section>

            <Section id="warranty" n={next()} title="No warranty">
                <p>
                    The Service is provided “as is” and “as available”. To the fullest extent the law allows, we make no promises
                    that it will be uninterrupted, error-free, secure or suitable for your purposes, or that any answer or data
                    will be accurate, and we exclude all implied warranties.
                </p>
            </Section>

            <Section id="liability" n={next()} title="Limitation of liability">
                <p>
                    <Strong>
                        You use the Service at your own risk. To the fullest extent the law allows, neither Questo nor the person
                        who owns, runs and develops it is responsible for any loss, damage, cost or liability that you, your team,
                        your customers or anyone else suffers in connection with the Service.
                    </Strong>{' '}
                    This includes loss of money, sales, customers, data or reputation; decisions made on AI answers; the Service
                    being unavailable; and your obligations to your customers or anyone else.
                </p>
                <p>If, despite this, we are found liable, then to the fullest extent the law allows:</p>
                <List
                    items={[
                        'we are not liable for any indirect or consequential loss, or for loss of profits, revenue, business, goodwill or data;',
                        'our total liability for all claims relating to the Service is limited to the greater of the fees you paid us in the 12 months before the claim and USD 50.',
                    ]}
                />
                <p>
                    These limits do not apply to liability that cannot be limited or excluded by law, such as for fraud, or for
                    death or personal injury caused by negligence.
                </p>
            </Section>

            <Section id="ending" n={next()} title="Suspension, deletion and closing your account">
                <Sub title="By you">
                    <List
                        items={[
                            <>You can delete single documents, conversations or agents, or all of your workspace data at once in Settings. Deletion is immediate and permanent; we cannot recover deleted data.</>,
                            <>To close your account completely, write to <Mail />. We will finish deleting it within 7 days and cancel any subscription. Details are in the {privacyLink('Privacy Policy', '#delete')}.</>,
                        ]}
                    />
                </Sub>
                <Sub title="By us">
                    <p>
                        We may suspend or close your account if you break these Terms, do not pay, put the Service or others at
                        risk, or if the law requires it. Where reasonable we will warn you first and give you time to export your
                        data. We may also stop offering the Service; if we do, we will give you at least 30 days’ notice.
                    </p>
                </Sub>
                <p>
                    Sections that by their nature should continue after your account ends (including Your Data, Your
                    responsibility and indemnity, No warranty, Limitation of liability and Governing law) continue to apply.
                </p>
            </Section>

            <Section id="changes" n={next()} title="Changes">
                <p>
                    We may update these Terms. If a change is significant, we will tell you by email or in the dashboard, and you
                    will be asked to accept the new Terms before you continue using the Service. If you do not agree, you can stop
                    using the Service and delete your data.
                </p>
            </Section>

            <Section id="law" n={next()} title="Governing law and disputes">
                <p>
                    These Terms are governed by the laws of {LEGAL.governingLaw}. If there is a dispute, please write to us first
                    at <Mail /> so we can try to solve it informally. If we cannot, the courts of {LEGAL.governingLaw} have
                    exclusive jurisdiction, unless the law of the country you live in gives you the right to bring a claim in
                    your own courts.
                </p>
            </Section>

            <Section id="general" n={next()} title="General">
                <List
                    items={[
                        'These Terms and the Privacy Policy are the whole agreement between you and us about the Service.',
                        'If any part of these Terms cannot be enforced, the rest still applies.',
                        'If we do not enforce a right straight away, we have not given it up.',
                        'You may not transfer your account or these Terms without our written consent. We may transfer them if the Service is sold or reorganised, and we will tell you.',
                        'We are not responsible for delays or failures caused by events outside our reasonable control.',
                    ]}
                />
            </Section>

            <Section id="contact" n={next()} title="Contact">
                <p>Questions about these Terms? Write to <Mail />.</p>
            </Section>
        </LegalDoc>
    );
}
