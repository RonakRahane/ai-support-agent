import { AlertTriangle } from './glyphs';
import { staleNote, type Freshness } from '../lib/freshness';

export function StaleNotice({ freshness, className = '' }: { freshness: Freshness; className?: string }) {
    const note = staleNote(freshness);
    if (!note) return null;
    return (
        <p role="status" className={`flex items-center gap-1.5 text-[12px] text-warning ${className}`}>
            <AlertTriangle size={13} aria-hidden />
            {note}
        </p>
    );
}
