import { TERMINAL_SOURCE_STATUSES, type SourceStatus } from '../../lib/api';

export function inFlightIds(
    documents: readonly { id: string; status: SourceStatus }[],
    alreadyWatched: readonly string[],
): string[] {
    return documents
        .filter((doc) => !TERMINAL_SOURCE_STATUSES.includes(doc.status))
        .map((doc) => doc.id)
        .filter((id) => !alreadyWatched.includes(id));
}
