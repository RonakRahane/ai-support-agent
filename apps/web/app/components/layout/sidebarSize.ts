export const RAIL_WIDTH = 64;
export const MIN_WIDTH = 160;
export const MAX_WIDTH = 320;
export const DEFAULT_WIDTH = 200;
// A drag that ends narrower than this folds to the rail; between it and MIN_WIDTH the edge resists.
export const SNAP_BELOW = 120;
export const KEY_STEP = 16;
export const SIDEBAR_COOKIE = 'sa_sidebar';

export interface SidebarSize {
    // The open width, kept while collapsed so opening again restores it.
    width: number;
    collapsed: boolean;
}

export const DEFAULT_SIZE: SidebarSize = { width: DEFAULT_WIDTH, collapsed: false };

export function shownWidth(size: SidebarSize): number {
    return size.collapsed ? RAIL_WIDTH : size.width;
}

export function sameSize(a: SidebarSize, b: SidebarSize): boolean {
    return a.collapsed === b.collapsed && a.width === b.width;
}

function openWidth(width: number): number {
    return Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, Math.round(width)));
}

export function dragTo(start: SidebarSize, edgeAt: number): SidebarSize {
    if (edgeAt < SNAP_BELOW) return { width: start.width, collapsed: true };
    return { width: openWidth(edgeAt), collapsed: false };
}

export function toggled(size: SidebarSize): SidebarSize {
    return { width: size.width, collapsed: !size.collapsed };
}

// Window-splitter keys: arrows step the edge, Home and End jump to the ends, Enter toggles.
export function keyed(size: SidebarSize, key: string): SidebarSize | null {
    switch (key) {
        case 'ArrowLeft':
            if (size.collapsed) return size;
            return size.width <= MIN_WIDTH
                ? { width: size.width, collapsed: true }
                : { width: openWidth(size.width - KEY_STEP), collapsed: false };
        case 'ArrowRight':
            return size.collapsed
                ? { width: MIN_WIDTH, collapsed: false }
                : { width: openWidth(size.width + KEY_STEP), collapsed: false };
        case 'Home':
            return { width: size.width, collapsed: true };
        case 'End':
            return { width: MAX_WIDTH, collapsed: false };
        case 'Enter':
            return toggled(size);
        default:
            return null;
    }
}

// "240" is open at 240 px; "240c" is the rail, reopening at 240 px. Anything else is the default.
export function readSizeCookie(value: string | null | undefined): SidebarSize {
    const match = /^(\d{1,4})(c?)$/.exec(value ?? '');
    if (!match) return DEFAULT_SIZE;
    return { width: openWidth(Number(match[1])), collapsed: match[2] === 'c' };
}

export function sizeCookie(size: SidebarSize): string {
    return `${SIDEBAR_COOKIE}=${openWidth(size.width)}${size.collapsed ? 'c' : ''}; Path=/; Max-Age=31536000; SameSite=Lax`;
}

export interface ShortcutKey {
    key: string;
    metaKey: boolean;
    ctrlKey: boolean;
    altKey: boolean;
    shiftKey: boolean;
    repeat?: boolean;
    isComposing?: boolean;
}

export function isToggleShortcut(event: ShortcutKey): boolean {
    if (event.repeat || event.isComposing || event.altKey || event.shiftKey) return false;
    return (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'b';
}

// Typing keeps ⌘B / Ctrl+B for itself: bold in a rich editor, nothing at all in a plain field.
export function isTyping(target: { tagName?: string; isContentEditable?: boolean } | null): boolean {
    if (!target) return false;
    if (target.isContentEditable) return true;
    const tag = target.tagName?.toUpperCase();
    return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
}
