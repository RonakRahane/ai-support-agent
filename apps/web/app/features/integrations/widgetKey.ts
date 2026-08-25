// Its own module so the test runner can load it without React.

import type { WidgetKeyState } from '../../lib/api';

// Null before the first read: the agent id may be a refused credential once the key is rotated.
export function snippetCredential(
    state: WidgetKeyState | null,
    agentId: string,
): string | null {
    if (state === null) return null;
    return state.public_key || agentId;
}
