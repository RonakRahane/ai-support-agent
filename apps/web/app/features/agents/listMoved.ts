// Widget autosaves and origin edits do not count as agents-list changes.

import { touches, type WriteEvent } from '../../lib/api/writes';

const AGENT_ROW = /^\/api\/v1\/agents(\/[^/?]+)?(\?|$)/;

export function agentListMoved(event: WriteEvent): boolean {
    if (!touches(event, '/api/v1/agents')) return false;
    return !event.path.startsWith('/api/v1/agents/') || AGENT_ROW.test(event.path);
}
