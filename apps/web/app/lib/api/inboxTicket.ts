// A null sentiment means unscored, not neutral; a null assignee means unclaimed.

export type InboxState =
    | 'ESCALATED'
    | 'ASSIGNED'
    | 'IN_PROGRESS'
    | 'WAITING_FOR_CUSTOMER'
    | 'RESOLVED'
    | 'CLOSED';

export type InboxPriority = 'critical' | 'high' | 'medium' | 'low';

export type SentimentLabel = 'positive' | 'neutral' | 'negative' | 'frustrated' | 'unknown';

export type SentimentTrend = 'declining' | 'improving' | 'stable' | 'insufficient_data';

export interface InboxSentiment {
    current: SentimentLabel | null;
    trend: SentimentTrend | string;
    confidence: number | null;
    updated_at: string | null;
    inferred: boolean;
    override: SentimentLabel | null;
    override_by: string | null;
    effective: SentimentLabel | null;
}

export interface InboxSla {
    first_response_due_at: string | null;
    resolution_due_at: string | null;
    first_response_breached: boolean;
    resolution_breached: boolean;
}

export type RefundTag = 'eligible' | 'not_eligible' | 'needs_review';

export interface RefundEligibility {
    tag: RefundTag;
    anchor_used: 'delivery_date' | 'order_date' | null;
    order_id: string | null;
    order_name: string | null;
    order_date: string | null;
    delivery_date: string | null;
    request_date: string;
    days_elapsed: number | null;
    window_days: number | null;
    reason: string;
}

export interface InboxTicket {
    ticket_id: string;
    conversation_id: string;
    agent_id: string | null;
    state: InboxState;
    status: 'pending' | 'assigned' | 'resolved' | 'closed';
    priority: InboxPriority;
    queue: string;
    reason: string;
    reason_code: string | null;
    assigned_to: string | null;
    resolved_by: string | null;
    created_at: string | null;
    updated_at: string | null;
    resolved_at: string | null;
    first_response_at: string | null;
    sla: InboxSla;
    sentiment: InboxSentiment;
    refund_tag?: RefundTag | null;
    refund_eligibility?: RefundEligibility | null;
}

// system lines were never shown to the customer; agent is a human, assistant is the AI.
export type TranscriptRole = 'user' | 'assistant' | 'agent' | 'system';

export interface TranscriptTurn {
    role: TranscriptRole | string;
    author_id: string | null;
    content: string;
    created_at: string | null;
    delivered_at: string | null;
    sentiment: {
        label: SentimentLabel;
        score: number | null;
        confidence: number | null;
        inferred: boolean;
        at: string | null;
    } | null;
}

export interface ThreadEvent {
    from_state: string | null;
    to_state: string;
    actor: string | null;
    actor_kind: string | null;
    reason: string | null;
    from_assignee: string | null;
    to_assignee: string | null;
    created_at: string | null;
}

export interface InboxTicketDetail extends InboxTicket {
    context: Record<string, unknown>;
    resolution_notes: string | null;
    transcript: TranscriptTurn[];
    history: ThreadEvent[];
    feedback: AnswerReview[];
}

export interface AnswerReview {
    rating: 'up' | 'down';
    comment: string;
    source: string;
    created_at: string | null;
    trace_id?: string;
}

export interface InboxReplyReceipt {
    id: string;
    conversation_id: string;
    role: 'agent';
    author_id: string;
    content: string;
    created_at: string | null;
    ticket_state: InboxState;
    first_response: boolean;
    delivery: 'live' | 'queued';
}
