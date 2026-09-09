import type { Viewer } from '../../lib/api';
import { BRAND } from '../../lib/brand';

export const PRODUCT_NAME = BRAND;

// Matches users.workspace_name, which is varchar(80).
export const MAX_NAME_LENGTH = 80;

export function workspaceLabel(viewer: Viewer | null | undefined): string {
    const named = viewer?.workspace_name?.trim();
    if (named) return named;
    const email = viewer?.email?.trim();
    if (email) return email;
    return PRODUCT_NAME;
}

export type NameVerdict =
    | { save: true; value: string | null; note: string }
    | { save: false; reason: string };

export function checkName(input: string): NameVerdict {
    const trimmed = input.trim();

    if (!trimmed) {
        return { save: true, value: null, note: 'Clears the name — the sidebar falls back to your email.' };
    }
    if (trimmed.length > MAX_NAME_LENGTH) {
        return {
            save: false,
            reason: `That is ${trimmed.length} characters. The limit is ${MAX_NAME_LENGTH}.`,
        };
    }
    return { save: true, value: trimmed, note: '' };
}

export function workspacePatch(
    nameInput: string,
    zoneInput: string,
    viewer: { workspace_name: string | null; display_timezone: string } | null,
): { workspace_name?: string; display_timezone?: string } | null {
    if (!viewer) return null;

    const verdict = checkName(nameInput);
    if (!verdict.save) return null;

    const patch: { workspace_name?: string; display_timezone?: string } = {};

    // Empty string clears the name; null would mean unchanged to the server.
    const wanted = verdict.value ?? '';
    if (wanted !== (viewer.workspace_name ?? '')) patch.workspace_name = wanted;

    const zone = zoneInput.trim();
    if (zone && zone !== viewer.display_timezone) patch.display_timezone = zone;

    return Object.keys(patch).length ? patch : null;
}
