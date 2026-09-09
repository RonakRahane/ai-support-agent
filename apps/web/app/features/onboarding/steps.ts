import type { AnalyticsSnapshot, DocumentSummary, WidgetKeyState } from '../../lib/api';
import { isPending, type Read, type ResolvedStep } from './status';

export interface AgentFacts {
    count: number;
}

export type SourceFact = Pick<
    DocumentSummary,
    'status' | 'chunk_count' | 'unreadable_page_count'
>;

export interface AnswerFacts {
    runs: number;
    answered: number;
}

export type InstallFacts = Pick<
    WidgetKeyState,
    'widget_first_seen_at' | 'widget_last_seen_at' | 'widget_last_origin'
>;

export interface OnboardingFacts {
    agents: Read<AgentFacts>;
    knowledge: Read<readonly SourceFact[]>;
    activity: Read<AnswerFacts>;
    origins: Read<readonly string[]>;
    install: Read<InstallFacts>;
}

const AGENTS_PATH = 'GET /api/v1/agents';
const DOCUMENTS_PATH = 'GET /api/v1/documents?agent_id=…';
const ANALYTICS_PATH = 'GET /api/v1/analytics/summary?days=0&agent_id=…&traffic=all';
const ORIGINS_PATH = 'GET /api/v1/agents/{id}/origins';
const WIDGET_KEY_PATH = 'GET /api/v1/agents/{id}/widget-key';

export function plural(count: number, noun: string, plural_ = `${noun}s`): string {
    return `${count} ${count === 1 ? noun : plural_}`;
}

type Resolution = Pick<ResolvedStep, 'status' | 'detail'>;

function unresolved<T>(read: Read<T>): Resolution | null {
    if (isPending(read)) return { status: 'checking', detail: 'Checking…' };
    if (read.error) {
        return { status: 'unknown', detail: `Could not check: ${read.error}` };
    }
    return null;
}

function step(
    id: ResolvedStep['id'],
    title: string,
    evidence: string,
    resolved: Resolution,
): ResolvedStep {
    return { id, title, evidence, ...resolved };
}

export function resolveAgent(facts: OnboardingFacts): ResolvedStep {
    const title = 'Create an agent';
    const pending = unresolved(facts.agents);
    if (pending) return step('agent', title, AGENTS_PATH, pending);

    const count = facts.agents.data?.count ?? 0;
    return step('agent', title, AGENTS_PATH, count > 0
        ? { status: 'done', detail: `${plural(count, 'agent')} on your account.` }
        : { status: 'todo', detail: 'No agents yet.' });
}

function needsAgent(facts: OnboardingFacts): Resolution | null {
    if (isPending(facts.agents)) return { status: 'checking', detail: 'Checking…' };
    if (facts.agents.error) {
        return { status: 'unknown', detail: 'Not checked: the agent list could not be read.' };
    }
    if ((facts.agents.data?.count ?? 0) === 0) {
        return { status: 'todo', detail: 'Nothing to check yet — this step belongs to an agent, and there is none.' };
    }
    return null;
}

export function resolveKnowledge(facts: OnboardingFacts): ResolvedStep {
    const title = 'Give it something to read';
    const blocked = needsAgent(facts);
    if (blocked) return step('knowledge', title, DOCUMENTS_PATH, blocked);

    const pending = unresolved(facts.knowledge);
    if (pending) return step('knowledge', title, DOCUMENTS_PATH, pending);

    const sources = facts.knowledge.data ?? [];
    const ready = sources.filter((source) => source.status === 'READY');
    const failed = sources.filter((source) => source.status === 'FAILED');
    const busy = sources.length - ready.length - failed.length;
    const chunks = ready.reduce((total, source) => total + (source.chunk_count || 0), 0);
    const lostPages = ready.reduce((total, source) => total + (source.unreadable_page_count || 0), 0);

    const resolved = ((): Resolution => {
        if (sources.length === 0) return { status: 'todo', detail: 'This agent has no sources.' };
        if (ready.length === 0 && busy > 0) {
            return {
                status: 'working',
                detail: `${plural(busy, 'source')} still indexing. Nothing is searchable until one finishes.`,
            };
        }
        if (ready.length === 0) {
            return {
                status: 'todo',
                detail: `${plural(failed.length, 'source')} failed to index, and nothing is searchable.`,
            };
        }
        if (chunks === 0) {
            return {
                status: 'attention',
                detail: `${plural(ready.length, 'source')} indexed but produced no searchable sections — the agent has nothing to cite.`,
            };
        }
        if (lostPages > 0) {
            return {
                status: 'attention',
                detail: `${plural(chunks, 'section')} searchable, but ${plural(lostPages, 'page')} could not be read and are not in there.`,
            };
        }
        return {
            status: 'done',
            detail: `${plural(ready.length, 'source')} indexed, ${plural(chunks, 'section')} searchable.`,
        };
    })();

    return step('knowledge', title, DOCUMENTS_PATH, resolved);
}

// Uses outcome counts, not the rounded answer_rate, which can read 0.0 after one answered run.
export function answerFacts(
    snapshot: Pick<AnalyticsSnapshot, 'total_runs' | 'outcome_breakdown'>,
): AnswerFacts {
    const answered = (snapshot.outcome_breakdown ?? []).find((row) => row.outcome === 'answered');
    return { runs: snapshot.total_runs ?? 0, answered: answered?.count ?? 0 };
}

export function resolveAnswer(facts: OnboardingFacts): ResolvedStep {
    const title = 'Ask it a question';
    const blocked = needsAgent(facts);
    if (blocked) return step('answer', title, ANALYTICS_PATH, blocked);

    const pending = unresolved(facts.activity);
    if (pending) return step('answer', title, ANALYTICS_PATH, pending);

    const { runs, answered } = facts.activity.data ?? { runs: 0, answered: 0 };
    const resolved = ((): Resolution => {
        if (runs === 0) {
            return { status: 'todo', detail: 'Nobody has asked it anything yet — not you from the dashboard, and not a customer.' };
        }
        if (answered === 0) {
            return {
                status: 'attention',
                detail: `${plural(runs, 'question')}, your own tests included, and none of them answered — every one was handed off or asked for clarification. This usually means the knowledge base is missing what was asked.`,
            };
        }
        return { status: 'done', detail: `${plural(runs, 'question')}, ${answered} answered — your own tests included.` };
    })();

    return step('answer', title, ANALYTICS_PATH, resolved);
}

export function resolveDomains(facts: OnboardingFacts): ResolvedStep {
    const title = 'Register your domain';
    const blocked = needsAgent(facts);
    if (blocked) return step('domains', title, ORIGINS_PATH, blocked);

    const pending = unresolved(facts.origins);
    if (pending) return step('domains', title, ORIGINS_PATH, pending);

    const origins = facts.origins.data ?? [];
    return step('domains', title, ORIGINS_PATH, origins.length > 0
        ? { status: 'done', detail: `${plural(origins.length, 'domain')} registered.` }
        : {
            status: 'todo',
            detail: 'No domain is registered, so this agent answers nobody: the widget will not appear on your site until you add one.',
        });
}

// widget_first_seen_at is set only for an allowed storefront origin, never the dashboard's own.
export function resolveInstall(facts: OnboardingFacts): ResolvedStep {
    const title = 'Put the snippet on your site';
    const blocked = needsAgent(facts);
    if (blocked) return step('install', title, WIDGET_KEY_PATH, blocked);

    const pending = unresolved(facts.install);
    if (pending) return step('install', title, WIDGET_KEY_PATH, pending);

    const seen = facts.install.data;
    return step('install', title, WIDGET_KEY_PATH, seen?.widget_first_seen_at
        ? {
            status: 'done',
            detail: `The widget on ${seen.widget_last_origin ?? 'a registered domain'} has opened a chat session with this agent.`,
        }
        : {
            status: 'todo',
            detail: 'No storefront has connected yet. The widget connects when a visitor first sends it a message on a registered domain — send one from your site, then re-check.',
        });
}

export function resolveSteps(facts: OnboardingFacts): ResolvedStep[] {
    return [
        resolveAgent(facts),
        resolveKnowledge(facts),
        resolveAnswer(facts),
        // Domains first: the allowlist fails closed, so a widget installed before them stays silent.
        resolveDomains(facts),
        resolveInstall(facts),
    ];
}
