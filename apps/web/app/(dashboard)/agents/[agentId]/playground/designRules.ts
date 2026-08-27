import type { SaveStatus } from './useWidgetConfig';

// Gate on loaded, not status: after a failed load, saving would write the defaults over the saved design.
export function canWriteDesign(loaded: boolean, status: SaveStatus): boolean {
    return loaded && status !== 'loading';
}

export function canAutosaveDesign(loaded: boolean, status: SaveStatus, dirty: boolean): boolean {
    return dirty && canWriteDesign(loaded, status);
}

export function designStatusLine(
    loaded: boolean,
    status: SaveStatus,
    error: string | null,
    isDirty: boolean,
): string {
    if (!loaded && status === 'error') {
        return 'Could not load this agent’s saved design, so nothing here will be saved. Reload the page to try again.';
    }
    if (status === 'error') return error ?? 'Could not save.';
    if (status === 'loading') return 'Loading…';
    if (status === 'saving') return 'Saving draft…';
    return isDirty ? 'Draft saved — not published yet' : 'Draft matches what is live';
}
