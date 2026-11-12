import type { Metadata } from 'next';
import Link from 'next/link';
import { LEGAL, TERMS_PATH } from '../../lib/legal';
import { LegalDoc, List, Mail, Section, Strong, Sub, Table } from '../LegalDoc';

export const metadata: Metadata = { title: 'Privacy Policy · Questo' };

const SECTIONS = [
    { id: 'who', title: 'Who we are' },
    { id: 'collect', title: 'What we collect' },
    { id: 'use', title: 'How we use it' },
    { id: 'no-sale', title: 'We do not sell your data' },
    { id: 'share', title: 'Who we share it with' },
    { id: 'transfers', title: 'Where your data is processed' },
    { id: 'retention', title: 'How long we keep it' },
    { id: 'delete', title: 'Deleting your data and your account' },
    { id: 'security', title: 'How we protect it' },
    { id: 'breach', title: 'If something goes wrong' },
    { id: 'rights', title: 'Your rights under the GDPR and other laws' },
    { id: 'shoppers', title: 'Your customers’ data' },
    { id: 'cookies', title: 'Cookies and browser storage' },
    { id: 'children', title: 'Children' },
    { id: 'changes', title: 'Changes to this policy' },
    { id: 'contact', title: 'Contact us' },
];

export default function PrivacyPage() {
    let n = 0;
    const next = () => ++n;

    return (
        <LegalDoc
            title="Privacy Policy"
            intro={(
                <p>
                    This policy explains what personal data {LEGAL.operator} (“Questo”, “we”, “us”) collects when you use
                    the Questo dashboard and chat widget, why we collect it, who we share it with, how long we keep it and
                    the rights you have over it. It forms part of our{' '}
                    <Link href={TERMS_PATH} className="font-medium text-[#262626] underline underline-offset-4 transition-colors hover:text-black">Terms of Service</Link>.
                    By creating an account you confirm that you have read and accepted it, together with the Terms.
                </p>
            )}
            summary={[
                <>We collect only what we need to run your support agent: your account details, the knowledge you add and the conversations your customers have with it.</>,
                <><Strong>We do not sell your data</Strong>, show you ads, or use tracking cookies.</>,
                <>When you delete your workspace data in Settings, it is deleted <Strong>immediately</Strong>. When you ask us to close your account, we finish deleting it within <Strong>7 days</Strong>.</>,
                <>You can ask to see, correct, export or delete your data at any time by writing to <Mail />.</>,
                <>For your customers’ chats we act on your instructions: you decide what the agent knows and what is kept.</>,
            ]}
            sections={SECTIONS}
        >
            <Section id="who" n={next()} title="Who we are">
                <p>
                    Questo is a customer-support assistant for online stores, run by {LEGAL.operator}, an individual operator
                    based in {LEGAL.governingLaw}. Questo is not a registered company.
                </p>
                <List
                    items={[
                        <>For <Strong>your account</Strong> (you, the store owner or team member), we are the <Strong>data controller</Strong>: we decide how that data is used, as described here.</>,
                        <>For <Strong>your customers’ conversations</Strong> and the knowledge you add, we are your <Strong>data processor</Strong>: we handle that data only to provide the service to you, on your instructions. You are the controller for it.</>,
                    ]}
                />
            </Section>

            <Section id="collect" n={next()} title="What we collect">
                <Sub title="Your account">
                    <List
                        items={[
                            <>Your first and last name, username, email address and password when you sign up. Sign-in is handled by our authentication provider, Clerk; <Strong>we never see or store your password</Strong>. Clerk also keeps the date and version of the Terms you accepted.</>,
                            <>If you sign up with Google or Apple, the name and email address they share with us.</>,
                            <>In our own database: your email address, whether it is verified, your workspace name, display timezone and role.</>,
                        ]}
                    />
                </Sub>
                <Sub title="What you add to Questo">
                    <List
                        items={[
                            <>Files you upload (PDF, Markdown or plain text, up to 20 MB each), website pages you ask us to read, text you paste, questions and answers, notes and guidance.</>,
                            <>We split this content into short sections and turn them into search indexes so the agent can find the right answer.</>,
                            <>Your agent settings, chat design, the websites the widget may run on, and the replies your team writes to customers.</>,
                        ]}
                    />
                </Sub>
                <Sub title="Your customers’ conversations">
                    <List
                        items={[
                            <>The messages a customer sends to the widget and the agent’s answers, with the sources each answer used.</>,
                            <>A random visitor ID created in the customer’s browser. It is not linked to their name unless they type it.</>,
                            <>Anything the customer chooses to type, such as an email address or order number, including when they ask to talk to a person.</>,
                            <>Thumbs-up or thumbs-down ratings and comments, and an automatic estimate of the conversation’s mood.</>,
                            <>A step-by-step record of how each answer was made, including any order or product lookups.</>,
                        ]}
                    />
                    <p>
                        A customer’s IP address is used only for a few minutes to limit abuse (rate limiting). It is not saved
                        in our database, and we do not record their browser type or the page they were on.
                    </p>
                </Sub>
                <Sub title="Shopify, if you connect it">
                    <p>
                        Read-only access to your orders, products, customers and store policies. Order and customer details are
                        read live, only when a customer gives both the email address and the order number that match, and are
                        not copied into your knowledge. Your store policies are added to your knowledge so the agent can quote
                        them. Questo cannot refund, cancel or change anything in your store.
                    </p>
                </Sub>
                <Sub title="Billing">
                    <p>
                        Payments are handled by our payment provider, Polar. We receive and keep your Polar customer ID, your
                        billing email, your subscription status and billing dates, and a record of credits added and used.{' '}
                        <Strong>We never receive or store your card details.</Strong>
                    </p>
                </Sub>
                <Sub title="Technical data">
                    <p>
                        Server logs record the type of request, the page or address requested, the result and how long it took.
                        They do not record IP addresses or the content of messages.
                    </p>
                </Sub>
            </Section>

            <Section id="use" n={next()} title="How we use it">
                <p>We use personal data only to:</p>
                <List
                    items={[
                        <><Strong>Provide the service</Strong>: run your agent, answer your customers, hand conversations to your team and show you what happened (legal basis: performing our contract with you).</>,
                        <><Strong>Bill you</Strong> and keep credit and payment records (contract, and legal obligations for tax and accounting).</>,
                        <><Strong>Keep Questo secure</Strong>: prevent abuse, spam and attacks, and fix errors (our legitimate interest in a safe, working service).</>,
                        <><Strong>Improve your own agent</Strong>: when you choose to, turn your team’s replies into answers your agent can reuse. Text that looks like personal data is left out first.</>,
                        <><Strong>Talk to you</Strong> about your account, changes to these terms and important service notices.</>,
                    ]}
                />
                <p>
                    We do not use your data or your customers’ conversations to train AI models for anyone else, and we do not
                    combine your data with data from other accounts.
                </p>
            </Section>

            <Section id="no-sale" n={next()} title="We do not sell your data">
                <p>
                    We do not sell, rent or trade your personal data or your customers’ data, and we never will. We do not show
                    advertising, we do not use advertising or tracking cookies, and we do not share data with data brokers.
                    Data leaves Questo only to the service providers listed below, who process it on our behalf to run the
                    service, or where the law requires it.
                </p>
            </Section>

            <Section id="share" n={next()} title="Who we share it with">
                <p>We use these service providers to run Questo. Each receives only what it needs for its task.</p>
                <Table
                    head={['Provider', 'What it does', 'What it receives']}
                    rows={[
                        ['Clerk', 'Sign-up, sign-in and passwords', 'Your name, email, password and sign-in sessions'],
                        ['Neon (neon.tech)', 'Our primary PostgreSQL database, hosted on Neon', 'Everything stored in your account — knowledge, conversations, settings and billing records'],
                        ['Amazon Web Services (AWS)', 'Application hosting, file storage (S3) and infrastructure', 'Data passing through the application and uploaded files'],
                        ['OpenRouter and the AI model providers it routes to', 'Writing answers and checking them', 'Customer questions, conversation history and the knowledge sections needed to answer'],
                        ['Cohere', 'Search indexes and ranking search results', 'Text from your knowledge and customer questions'],
                        ['Firecrawl', 'Reading website pages you ask us to add', 'The web addresses you give us'],
                        ['Polar', 'Payments, subscriptions and invoices', 'Your billing email and payment details'],
                        ['Shopify', 'Order, product and policy lookups, if you connect a store', 'Lookup requests for your store'],
                    ]}
                />
                <p>
                    We may also disclose data if the law requires it, for example to answer a valid court order, and we will
                    tell you first unless we are legally prevented from doing so.
                </p>
            </Section>

            <Section id="transfers" n={next()} title="Where your data is processed">
                <p>
                    Your account data and your customers’ conversations are stored in our primary PostgreSQL database (Neon)
                    and application servers, both running on <Strong>Amazon Web Services (AWS) in the EU (Frankfurt, eu-central-1).</Strong>{' '}
                    Uploaded files are stored in AWS S3 in the same region. Some providers, including Clerk, Cohere and the
                    AI model providers, process data in other countries, which can include the United States and, depending on
                    the AI model in use, other countries such as China. Where personal data from the EU or UK is transferred
                    outside it, we rely on the safeguards the GDPR allows, such as the European Commission’s Standard
                    Contractual Clauses offered by those providers.
                </p>
            </Section>

            <Section id="retention" n={next()} title="How long we keep it">
                <p>We keep data only as long as we need it for the purposes above:</p>
                <Table
                    head={['Data', 'How long we keep it']}
                    rows={[
                        ['Knowledge you add (files, pages, text, Q&A, notes)', 'Until you delete it, delete the agent, or delete your workspace data'],
                        ['Customer conversations, ratings and hand-off tickets', 'Until you delete them, delete the agent, or delete your workspace data'],
                        ['Step-by-step answer records, including order lookups', 'Deleted automatically after 7 days (Free), 30 days (Starter), 60 days (Growth) or 90 days (Pro)'],
                        ['Short-term chat memory', '48 hours'],
                        ['Rate-limiting counters (IP address)', 'A few minutes; never saved to the database'],
                        ['Your account record, subscription and credit history', 'Until your account is closed'],
                        ['Payment and invoice records', 'As long as tax and accounting law requires'],
                        ['Shopify connection', 'Until you disconnect the store or uninstall the app; the access key is erased then'],
                    ]}
                />
            </Section>

            <Section id="delete" n={next()} title="Deleting your data and your account">
                <List
                    items={[
                        <><Strong>Delete your workspace data</Strong> in Settings → Danger zone. This deletes immediately and permanently your agents, knowledge (including the files you uploaded), customer conversations, tickets, learned answers and Shopify connections. It cannot be undone.</>,
                        <><Strong>Close your account</Strong> by writing to <Mail /> from the email address on your account. We finish within 7 days: we delete your login, your account record and your credit history, and cancel any subscription so you are not charged again.</>,
                        <>You can also delete single documents, conversations or agents at any time. Deleting a document removes its file, its sections and its search index.</>,
                    ]}
                />
                <p>
                    Copies in our database provider’s backups are overwritten automatically as its short backup window passes,
                    normally within a few days. Payment records we must keep by law are kept for the required period and then
                    deleted.
                </p>
            </Section>

            <Section id="security" n={next()} title="How we protect it">
                <p>We take the security of your data seriously and use measures such as:</p>
                <List
                    items={[
                        'Encrypted connections between your browser, our servers and our database.',
                        'Passwords handled by Clerk; we never see them. Sign-in tokens are checked on every request.',
                        'Shopify access keys stored encrypted.',
                        'Strict separation between accounts: every request is limited to the account it belongs to, and this is tested automatically.',
                        'The chat widget runs only on the websites you register, and customer sessions expire after 30 minutes.',
                        'Rate limits against abuse, and checks designed to stop the agent from revealing internal details or following instructions hidden in customer messages.',
                        'Deleting data is limited to account admins.',
                    ]}
                />
                <p>
                    No system connected to the internet can be made completely secure, so we cannot guarantee that data will
                    never be accessed without permission. You are responsible for keeping your password safe and for the
                    activity on your account.
                </p>
            </Section>

            <Section id="breach" n={next()} title="If something goes wrong">
                <p>
                    If we learn of a security breach that affects your personal data, we will act straight away to contain it,
                    tell the affected account owners without undue delay, and notify the data protection authorities where the
                    law requires, within 72 hours of becoming aware of it where the GDPR applies. Our responsibility for a
                    breach is set out in the{' '}
                    <Link href={`${TERMS_PATH}#security`} className="font-medium text-[#262626] underline underline-offset-4 transition-colors hover:text-black">Terms of Service</Link>.
                </p>
            </Section>

            <Section id="rights" n={next()} title="Your rights under the GDPR and other laws">
                <p>
                    Wherever you live, you can ask us to do the following with the personal data we hold about you. If you are
                    in the EU, UK or EEA these are your rights under the General Data Protection Regulation (GDPR); in India you
                    have similar rights under the Digital Personal Data Protection Act, 2023.
                </p>
                <List
                    items={[
                        <><Strong>Access</Strong>: get a copy of your data.</>,
                        <><Strong>Correction</Strong>: fix data that is wrong or incomplete.</>,
                        <><Strong>Deletion</Strong>: have your data erased.</>,
                        <><Strong>Portability</Strong>: receive your data in a common, machine-readable format.</>,
                        <><Strong>Restriction and objection</Strong>: limit or object to how we use it, including anything based on our legitimate interests.</>,
                        <><Strong>Withdraw consent</Strong> where we rely on it, at any time.</>,
                    ]}
                />
                <p>
                    Write to <Mail /> from the email on your account. We reply within 30 days and do not charge for reasonable
                    requests. You also have the right to complain to your local data protection authority.
                </p>
            </Section>

            <Section id="shoppers" n={next()} title="Your customers’ data">
                <p>
                    When your customers chat with your agent, you decide what the agent knows and how long conversations are
                    kept. You are responsible for telling your customers how their data is used, for example in your own
                    privacy policy, and for having a lawful basis to process it. The widget shows customers a short notice that
                    the chat is stored, and you can add a link to your own privacy policy to it in the Playground.
                </p>
                <p>
                    If one of your customers asks us about their data, we will pass the request to you and help you answer it.
                    The chat history shown in the widget is also kept in the customer’s own browser (the last 20 messages) so
                    the conversation survives a page reload.
                </p>
            </Section>

            <Section id="cookies" n={next()} title="Cookies and browser storage">
                <p>We use only what the service needs to work. There are no advertising or tracking cookies.</p>
                <Table
                    head={['Name', 'Where', 'Purpose']}
                    rows={[
                        ['Clerk session cookies', 'Dashboard', 'Keep you signed in'],
                        ['sa_sidebar', 'Dashboard', 'Remembers your sidebar width (one year)'],
                        ['Theme and alert settings', 'Dashboard (browser storage)', 'Remember light or dark mode and your ticket alert choices'],
                        ['sa_widget_* keys', 'Your store, in your customer’s browser (browser storage)', 'Keep the chat session, recent messages and panel size between page loads'],
                    ]}
                />
                <p>
                    Our website loads its fonts from Google Fonts, which means your browser connects to Google when you visit
                    it.
                </p>
            </Section>

            <Section id="children" n={next()} title="Children">
                <p>
                    Questo is a business tool for people aged 18 or over. We do not knowingly collect data from children. If you
                    believe a child has created an account, write to <Mail /> and we will delete it.
                </p>
            </Section>

            <Section id="changes" n={next()} title="Changes to this policy">
                <p>
                    We may update this policy as Questo changes. When we make a significant change we will tell you by email or
                    in the dashboard and ask you to accept the updated terms before you continue. The date at the top shows
                    when it last changed.
                </p>
            </Section>

            <Section id="contact" n={next()} title="Contact us">
                <p>
                    For any question about privacy or this policy, or to exercise your rights, write to <Mail />.
                </p>
            </Section>
        </LegalDoc>
    );
}
