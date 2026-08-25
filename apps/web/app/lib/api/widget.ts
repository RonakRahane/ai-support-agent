// Saving a draft never reaches customers; publish takes no body, so only a validated draft goes live.

import type { WidgetDesign } from '@repo/widget-core/config';
import { request, type TokenGetter } from './http';

export interface WidgetVersion {
    version: number;
    published_at: string;
    design: WidgetDesign;
}

export interface WidgetConfigState {
    published: WidgetDesign;
    draft: WidgetDesign;
    is_dirty: boolean;
    is_live: boolean;
    published_version: number;
    published_at: string | null;
    versions: WidgetVersion[];
}

export interface WidgetKeyState {
    public_key: string | null;
    rotated_at: string | null;
    legacy_agent_id_accepted: boolean;
    widget_first_seen_at: string | null;
    widget_last_seen_at: string | null;
    widget_last_origin: string | null;
}

export function createWidgetApi(getToken: TokenGetter) {
    const base = (agentId: string) =>
        `/api/v1/agents/${encodeURIComponent(agentId)}/widget`;

    const keyBase = (agentId: string) =>
        `/api/v1/agents/${encodeURIComponent(agentId)}/widget-key`;

    return {
        getWidgetConfig: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<WidgetConfigState>(getToken, base(agentId), { fresh: options.fresh }),

        // Server-sanitised page: render it only in an iframe with an empty sandbox and srcdoc.
        previewMerchantPage: (agentId: string, url: string) =>
            request<{ html: string; final_url: string }>(
                getToken,
                `/api/v1/agents/${encodeURIComponent(agentId)}/preview-proxy?url=${encodeURIComponent(url)}`,
            ),

        getWidgetKey: (agentId: string, options: { fresh?: boolean } = {}) =>
            request<WidgetKeyState>(getToken, keyBase(agentId), { fresh: options.fresh }),

        // Breaks every live session and any snippet using the raw agent id; warn the merchant first.
        rotateWidgetKey: (agentId: string) =>
            request<WidgetKeyState>(getToken, `${keyBase(agentId)}/rotate`, {
                method: 'POST',
                body: {},
            }),

        saveWidgetDraft: (agentId: string, design: WidgetDesign) =>
            request<WidgetConfigState>(getToken, `${base(agentId)}/draft`, {
                method: 'PUT',
                body: design,
            }),

        publishWidgetConfig: (agentId: string) =>
            request<WidgetConfigState>(getToken, `${base(agentId)}/publish`, {
                method: 'POST',
            }),

        unpublishWidgetConfig: (agentId: string) =>
            request<WidgetConfigState>(getToken, `${base(agentId)}/unpublish`, {
                method: 'POST',
            }),

        rollbackWidgetConfig: (agentId: string, version: number) =>
            request<WidgetConfigState>(getToken, `${base(agentId)}/rollback`, {
                method: 'POST',
                body: { version },
            }),
    };
}
