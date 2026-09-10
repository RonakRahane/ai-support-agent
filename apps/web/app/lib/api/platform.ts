// getNotice is open to everyone; the rest is admin-only, enforced on the server.

import { request, type TokenGetter } from './http';

export type NoticeLevel = 'info' | 'warning' | 'critical';

export interface PlatformNotice {
    id: string;
    message: string;
    level: NoticeLevel;
    created_at: string | null;
}

export interface AdminNotice extends PlatformNotice {
    is_active: boolean;
    starts_at: string | null;
    ends_at: string | null;
    created_by: string;
}

export interface DeadLetteredJob {
    function?: string;
    job_id?: string;
    error?: string;
    worker?: string;
    failed_at?: string;
    [key: string]: unknown;
}

// Platform rows only: admins checking health have no business reading merchants' tickets.
export interface StrandedAgents {
    model: string | null;
    agents: number;
    problem: string;
}

export interface PlatformFailures {
    // null means unknown (the list could not be read), not empty.
    dead_lettered_jobs: DeadLetteredJob[] | null;
    stranded_agents: StrandedAgents[];
}

// Metadata only, never the customer's words.
export interface FleetRun {
    trace_id: string;
    created_at: string;
    agent_id: string | null;
    agent_name: string | null;
    source: string | null;
    outcome: string | null;
    status: string;
    wall_time_ms: number;
    tool_call_count: number;
    prompt_tokens: number;
    completion_tokens: number;
    total_cost_usd: number;
    confidence_score: number | null;
    verification_passed: boolean | null;
    model: string | null;
}

export interface ServerLogLine {
    at: number;
    level: 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL' | string;
    logger: string;
    message: string;
    request_id: string | null;
}

export interface ServerLog {
    lines: ServerLogLine[];
    capacity: number;
    process_started_at: number;
}

export function createPlatformApi(getToken: TokenGetter) {
    return {
        getNotice: (options: { fresh?: boolean } = {}) =>
            request<{ notice: PlatformNotice | null }>(getToken, '/api/v1/notice', options)
                .then((r) => r.notice),

        listNotices: () => request<AdminNotice[]>(getToken, '/api/v1/admin/notices'),

        postNotice: (body: {
            message: string; level: NoticeLevel;
            starts_at?: string | null; ends_at?: string | null;
        }) => request<AdminNotice>(getToken, '/api/v1/admin/notices', { method: 'POST', body }),

        retireNotice: (id: string) =>
            request<AdminNotice>(getToken, `/api/v1/admin/notices/${encodeURIComponent(id)}/retire`, {
                method: 'POST',
            }),

        deleteNotice: (id: string) =>
            request<void>(getToken, `/api/v1/admin/notices/${encodeURIComponent(id)}`, {
                method: 'DELETE',
            }),

        getPlatformFailures: (limit = 25, options: { fresh?: boolean } = {}) =>
            request<PlatformFailures>(getToken, `/api/v1/admin/failures?limit=${limit}`, { fresh: options.fresh }),

        deleteFailedJob: (jobId: string) =>
            request<{ removed: number }>(getToken, `/api/v1/admin/failures/jobs/${encodeURIComponent(jobId)}`, {
                method: 'DELETE',
            }),

        clearFailedJobs: () =>
            request<{ removed: number }>(getToken, '/api/v1/admin/failures/jobs', { method: 'DELETE' }),

        getFleetRuns: (limit = 50, outcome?: string, options: { fresh?: boolean } = {}) =>
            request<{ runs: FleetRun[] }>(
                getToken,
                `/api/v1/admin/runs?limit=${limit}${outcome ? `&outcome=${encodeURIComponent(outcome)}` : ''}`,
                { fresh: options.fresh },
            ).then((r) => r.runs),

        getServerLog: (
            level: 'INFO' | 'WARNING' | 'ERROR' = 'WARNING', limit = 200, contains = '',
            options: { fresh?: boolean } = {},
        ) =>
            request<ServerLog>(
                getToken,
                `/api/v1/admin/logs?level=${level}&limit=${limit}${contains ? `&contains=${encodeURIComponent(contains)}` : ''}`,
                { fresh: options.fresh },
            ),
    };
}
