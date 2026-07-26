export function personLabel(id: string | null | undefined, viewerId: string | null | undefined): string | null {
    const who = id?.trim();
    if (!who) return null;
    return viewerId && who === viewerId ? 'you' : 'a teammate';
}
