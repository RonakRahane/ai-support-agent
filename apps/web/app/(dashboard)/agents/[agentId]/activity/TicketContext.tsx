'use client';

import { Badge } from '@repo/ui/badge';
import { Panel } from '@repo/ui/card';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import type { InboxTicketDetail, RefundEligibility, TraceToolCall } from '../../../../lib/api';
import type { ShopifyContext } from '../../../../features/inbox/useShopify';
import { shopifyCalls } from '../../../../features/inbox/timeline';
import { timeAgo } from '../../../../features/inbox/format';
import { handoffLabel } from '../../../../features/testing/conversation';
import { replyToAddress } from '../../../../features/inbox/replyTo';

function text(value: unknown): string | null {
    return typeof value === 'string' && value.trim() ? value : null;
}

function Missing({ children }: { children: React.ReactNode }) {
    return <p className="text-[13px] leading-relaxed text-muted">{children}</p>;
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
    return (
        <div className="flex items-baseline justify-between gap-4 py-2 text-[13px] first:pt-0 last:pb-0">
            <span className="shrink-0 text-muted">{label}</span>
            <span className="min-w-0 truncate text-right font-mono text-[12px] text-foreground" title={typeof value === 'string' ? value : undefined}>{value}</span>
        </div>
    );
}

function formatDate(value: string | null | undefined): string {
    if (!value) return 'not recorded';
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return value;
    return parsed.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
}

function refundPresentation(tag: RefundEligibility['tag']): { label: string; tone: 'success' | 'danger' | 'warning' } {
    if (tag === 'eligible') return { label: 'Eligible for refund', tone: 'success' };
    if (tag === 'not_eligible') return { label: 'Not eligible for refund', tone: 'danger' };
    return { label: 'Needs human review', tone: 'warning' };
}

export function EscalationPanel({ detail }: { detail: InboxTicketDetail }) {
    const context = detail.context ?? {};
    const query = text(context.query);
    const confidence = typeof context.confidence_score === 'number' ? context.confidence_score : null;
    const docs = Array.isArray(context.docs_searched) ? context.docs_searched : [];
    const replyTo = replyToAddress(context);
    const refund = detail.refund_eligibility ?? null;
    const summary = text(context.conversation_summary);

    return (
        <Panel
            title="Why it was handed over"
            hint="Recorded by the agent when it handed the conversation over."
        >
            <p className="text-[13px] leading-relaxed text-foreground">{detail.reason}</p>
            {detail.reason_code && (
                <span className="mt-2 inline-flex" title={detail.reason_code}>
                    <Badge className="normal-case tracking-normal">{handoffLabel(detail.reason_code)}</Badge>
                </span>
            )}
            <div className="mt-4 divide-y">
                {replyTo && (
                    <Field
                        label="Reply to"
                        value={
                            <a href={`mailto:${replyTo}`} className="underline decoration-subtle underline-offset-2 hover:decoration-foreground">
                                {replyTo}
                            </a>
                        }
                    />
                )}
                {query && <Field label="Question" value={query} />}
                <Field
                    label="Confidence"
                    value={confidence === null ? 'not recorded' : `${Math.round(confidence * 100)}%`}
                />
                <Field
                    label="Documents searched"
                    value={docs.length === 0 ? 'none recorded' : String(docs.length)}
                />
            </div>
            {refund && (
                <div className="mt-4 rounded-lg border bg-surface/60 p-3">
                    <div className="flex items-center justify-between gap-2">
                        <span className="text-[12px] font-medium text-foreground">Refund check</span>
                        <Badge tone={refundPresentation(refund.tag).tone}>
                            {refundPresentation(refund.tag).label}
                        </Badge>
                    </div>
                    <p className="mt-1.5 text-[12px] leading-relaxed text-muted">{refund.reason}</p>
                    <div className="mt-2 divide-y">
                        {refund.order_name && <Field label="Order" value={refund.order_name} />}
                        <Field label="Order date" value={formatDate(refund.order_date)} />
                        <Field label="Delivery date" value={formatDate(refund.delivery_date)} />
                        <Field label="Requested" value={formatDate(refund.request_date)} />
                    </div>
                </div>
            )}
            {summary && (
                <div className="mt-4 rounded-lg border bg-surface/60 p-3">
                    <span className="text-[12px] font-medium text-foreground">Conversation summary</span>
                    <pre className="mt-1.5 whitespace-pre-wrap font-sans text-[12px] leading-relaxed text-muted">
                        {summary}
                    </pre>
                </div>
            )}
            <details className="mt-4">
                <summary className="cursor-pointer text-[12px] text-muted transition-colors hover:text-foreground">Raw context</summary>
                <pre className="mt-2 max-h-56 overflow-auto rounded-lg border bg-surface p-2.5 text-[11px] leading-relaxed">
                    {JSON.stringify(context, null, 2)}
                </pre>
            </details>
        </Panel>
    );
}

export function SuggestedResponsePanel({ detail }: { detail: InboxTicketDetail }) {
    const suggested = text(detail.context?.suggested_response);
    if (!suggested) return null;
    return (
        <Panel title="Suggested response" hint="What the agent proposed saying.">
            <FormattedMessage content={suggested} size="sm" />
        </Panel>
    );
}

export function CustomerPanel({ detail }: { detail: InboxTicketDetail }) {
    return (
        <Panel
            title="Customer"
            hint="The identifiers stored for this conversation."
        >
            <div className="divide-y">
                <Field label="Ticket" value={detail.ticket_id} />
                <Field label="Conversation" value={detail.conversation_id} />
                <Field label="Queue" value={detail.queue} />
                <Field label="Opened" value={timeAgo(detail.created_at)} />
                <Field label="Last change" value={timeAgo(detail.updated_at)} />
            </div>
            <div className="mt-4" />
            <Missing>
                No customer name or account is attached to conversations. Anything the customer
                shared about themselves is in the transcript.
            </Missing>
        </Panel>
    );
}

function ShopifyBody({ shopify, calls }: { shopify: ShopifyContext; calls: TraceToolCall[] }) {
    if (!shopify.loaded) return <Missing>Checking for a connected store…</Missing>;
    if (shopify.error) return <Missing>Could not check for a connected store: {shopify.error}</Missing>;
    if (!shopify.configured) {
        return <Missing>Connecting a Shopify store is not available right now.</Missing>;
    }
    if (shopify.connections.length === 0) {
        return <Missing>No Shopify store is connected to this account, so there is no order context to show.</Missing>;
    }
    if (calls.length === 0) {
        return (
            <Missing>
                Connected to {shopify.connections.map((c) => c.shop_domain).join(', ')}. The agent made
                no store lookups on this conversation.
            </Missing>
        );
    }
    return (
        <ul className="space-y-1.5">
            {calls.map((call) => (
                <li key={call.id} className="rounded-lg border bg-surface p-2.5 text-[12px]">
                    <div className="flex items-center gap-2">
                        <span className="font-mono text-foreground">{call.tool_name}</span>
                        <Badge tone={call.success ? 'success' : 'danger'}>
                            {call.success ? 'ok' : 'failed'}
                        </Badge>
                    </div>
                    <pre className="mt-1.5 max-h-28 overflow-auto text-[11px] leading-relaxed text-muted">
                        {JSON.stringify(call.result_summary ?? call.arguments ?? {}, null, 2)}
                    </pre>
                </li>
            ))}
        </ul>
    );
}

export function ShopifyPanel({ shopify, calls }: {
    shopify: ShopifyContext;
    calls: TraceToolCall[];
}) {
    return (
        <Panel
            title="Shopify"
            hint="What the agent looked up in the store during this conversation."
        >
            <ShopifyBody shopify={shopify} calls={shopifyCalls(calls)} />
        </Panel>
    );
}
