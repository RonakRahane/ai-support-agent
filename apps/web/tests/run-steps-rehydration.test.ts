import test from 'node:test';
import assert from 'node:assert/strict';

import {
    buildActivityFromTrace,
    extractTraceDetails,
    formatToolCallLabel,
    runStepsHeader,
} from '../app/features/testing/runSteps.ts';
import type { ConversationTraceBlock } from '../app/lib/api';

test('formatToolCallLabel renders human-friendly descriptions for store and system tools', () => {
    assert.equal(
        formatToolCallLabel('shopify_search_products', { query: 'running shoes' }),
        'Checked price and stock for running shoes',
    );
    assert.equal(
        formatToolCallLabel('shopify_search_products', {}),
        'Checked product price and stock',
    );
    assert.equal(
        formatToolCallLabel('shopify_get_order', { order_number: '1042' }),
        'Checked order #1042',
    );
    assert.equal(
        formatToolCallLabel('shopify_get_order', {}),
        'Checked order details',
    );
    assert.equal(formatToolCallLabel('shopify_get_customer'), 'Looked up customer account');
    assert.equal(formatToolCallLabel('search_kb'), 'Searched store documentation');
    assert.equal(formatToolCallLabel('search_kb_keyword'), 'Searched store documentation');
    assert.equal(formatToolCallLabel('get_customer_profile'), 'Looked up customer details');
    assert.equal(formatToolCallLabel('get_past_conversations'), 'Looked at earlier conversations');
    assert.equal(formatToolCallLabel('custom_tool_run'), 'Ran custom tool run');
});

test('buildActivityFromTrace turns tool calls and verification into ordered RunSteps', () => {
    const traceBlock: ConversationTraceBlock = {
        trace_id: 't_1',
        agent_run_id: 'run_1',
        feedback: null,
        phases: [
            {
                id: 'p_1',
                action: 'agent_loop',
                reasoning: 'Customer asked for return policy.',
                input_data: null,
                output_data: null,
                confidence_score: 0.95,
                confidence_factors: { policy_match: 0.98 },
                policy_applied: null,
                tokens_used: 120,
                duration_ms: 450,
                created_at: '2026-11-09T10:00:00Z',
            },
            {
                id: 'p_2',
                action: 'safety_buffer_verification',
                reasoning: 'Verified all return constraints.',
                input_data: null,
                output_data: null,
                confidence_score: 0.95,
                confidence_factors: null,
                policy_applied: null,
                tokens_used: 40,
                duration_ms: 150,
                created_at: '2026-11-09T10:00:01Z',
            },
        ],
        tool_calls: [
            {
                id: 'tc_1',
                tool_name: 'search_kb',
                iteration: 0,
                arguments: { query: 'returns' },
                result_summary: { found: 1 },
                success: true,
                error: null,
                is_terminal: false,
                duration_ms: 220,
                created_at: '2026-11-09T10:00:00.500Z',
            },
        ],
    };

    const steps = buildActivityFromTrace(traceBlock);
    assert.equal(steps.length, 2);
    assert.deepEqual(steps[0], {
        label: 'Searched store documentation',
        kind: 'done',
        count: 1,
        atMs: null,
        ms: 220,
    });
    assert.deepEqual(steps[1], {
        label: 'Checked the answer',
        kind: 'check',
        count: 1,
        atMs: null,
        ms: 150,
    });
});

test('extractTraceDetails gathers reasoning, factors, duration, and activity for rehydration', () => {
    const traceBlock: ConversationTraceBlock = {
        trace_id: 't_2',
        agent_run_id: 'run_2',
        feedback: null,
        phases: [
            {
                id: 'p_1',
                action: 'classified',
                reasoning: null,
                input_data: null,
                output_data: null,
                confidence_score: null,
                confidence_factors: null,
                policy_applied: null,
                tokens_used: 50,
                duration_ms: 80,
                created_at: '2026-11-09T10:00:00Z',
            },
            {
                id: 'p_2',
                action: 'agent_loop',
                reasoning: 'Customer asked about jacket sizing.',
                input_data: null,
                output_data: null,
                confidence_score: 0.92,
                confidence_factors: { coverage: 0.95, groundness: 0.9 },
                policy_applied: null,
                tokens_used: 200,
                duration_ms: 800,
                created_at: '2026-11-09T10:00:01Z',
            },
        ],
        tool_calls: [
            {
                id: 'tc_1',
                tool_name: 'shopify_search_products',
                iteration: 0,
                arguments: { query: 'leather jacket' },
                result_summary: null,
                success: true,
                error: null,
                is_terminal: false,
                duration_ms: 320,
                created_at: '2026-11-09T10:00:01.200Z',
            },
        ],
    };

    const details = extractTraceDetails(traceBlock);
    assert.equal(details.confidenceReasoning, 'Customer asked about jacket sizing.');
    assert.deepEqual(details.confidenceFactors, { coverage: 0.95, groundness: 0.9 });
    assert.equal(details.confidenceScore, 0.92);
    assert.equal(details.durationMs, 80 + 800 + 320);
    assert.equal(details.activity.length, 1);
    assert.equal(details.activity[0]!.label, 'Checked price and stock for leather jacket');
    assert.equal(runStepsHeader(details.activity, details.durationMs), 'Checked 1 thing · 1.2s');
});

