'use client';

import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { useCallback, useId, useState, type ReactNode } from 'react';
import { cn } from '@repo/ui/cn';
import {
    BookOpen, Brain, ChevronDown, ExternalLink, FileText, Globe, HelpCircle, MessageSquare, ScrollText, Store, Wrench,
} from './glyphs';
import type { CitationItem, CitationKind } from '../features/testing/conversation';

const EASE_OUT = [0.16, 1, 0.3, 1] as const;
const SPRING_LAYOUT = { type: 'spring', stiffness: 360, damping: 32, mass: 0.6 } as const;
const SPRING_SWAP = { type: 'spring', stiffness: 460, damping: 30, mass: 0.55 } as const;

const KIND_ICON: Record<CitationKind, typeof Globe> = {
    page: Globe, document: FileText, text: ScrollText, qa: HelpCircle, note: Brain, store: Store, conversation: MessageSquare, live: Wrench,
};
const KIND_LABEL: Record<CitationKind, string> = {
    page: 'Web page', document: 'Document', text: 'Text note', qa: 'Q&A pair', note: 'Memory note', store: 'Store lookup', conversation: 'Earlier in this conversation', live: 'Live data',
};

function targetId(prefix: string, id: string) {
    return `${prefix}-${id.replace(/[^a-zA-Z0-9_-]/g, '-')}`;
}

// decode() rather than onError: an image can fail before React attaches the handler.
export function CitationFavicon({ url, kind, className }: { url?: string; kind: CitationKind; className?: string }) {
    const src = url && kind === 'page' ? faviconFor(url) : null;
    const [failed, setFailed] = useState<string | null>(null);
    const usable = src && src !== failed ? src : null;
    const ref = useCallback((img: HTMLImageElement | null) => {
        if (!img || !usable) return;
        let released = false;
        img.decode().catch(() => { if (!released) setFailed(usable); });
        return () => { released = true; };
    }, [usable]);
    const Glyph = KIND_ICON[kind];
    return (
        <span aria-hidden="true" className={cn('grid size-5 shrink-0 place-items-center text-muted', className)}>
            {usable ? (
                // eslint-disable-next-line @next/next/no-img-element -- a third-party favicon; next/image would proxy it through this origin
                <img ref={ref} src={usable} alt="" width={16} height={16} referrerPolicy="no-referrer" className="size-4 rounded-sm object-contain" />
            ) : (
                <Glyph size={14} strokeWidth={1.5} />
            )}
        </span>
    );
}

function faviconFor(url: string): string | null {
    try { return new URL('/favicon.ico', url).toString(); } catch { return null; }
}

function CitationRow({ citation, index, idPrefix }: { citation: CitationItem; index: number; idPrefix: string }) {
    const body = (
        <>
            <CitationFavicon url={citation.url} kind={citation.kind} />
            <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-0.5">
                    <span className="truncate text-[13px] font-medium text-foreground/80 transition-colors group-hover/citation:text-foreground">
                        {citation.title}
                    </span>
                    <span className="min-w-0 truncate text-xs text-muted/70">{citation.domain ?? KIND_LABEL[citation.kind]}</span>
                </span>
                {citation.excerpt && <span className="line-clamp-2 text-xs text-muted leading-relaxed">{citation.excerpt}</span>}
            </span>
            <span className="flex shrink-0 items-center gap-1.5">
                {citation.score !== undefined && (
                    <span className="text-[10px] font-mono tabular-nums text-muted" title="How well this passage matched the question">
                        {Math.round(citation.score * 100)}%
                    </span>
                )}
                <span className="grid size-5 place-items-center rounded-md bg-foreground/[0.05] text-[10px] font-semibold tabular-nums text-muted">{index}</span>
                {citation.url && <ExternalLink size={14} className="text-muted/40 transition-colors group-hover/citation:text-muted" />}
            </span>
        </>
    );
    const className = 'group/citation flex items-start gap-2 rounded-md px-1.5 py-1.5 outline-none focus-visible:ring-2 focus-visible:ring-subtle';
    const id = targetId(idPrefix, citation.id);
    return citation.url ? (
        <a id={id} href={citation.url} target="_blank" rel="noreferrer noopener" className={cn(className, 'hover:bg-surface-hover')}>{body}</a>
    ) : (
        <div id={id} className={className}>{body}</div>
    );
}

export function CitationList({ citations, idPrefix, className }: { citations: CitationItem[]; idPrefix?: string; className?: string }) {
    const reduce = useReducedMotion() ?? false;
    const baseId = useId();
    const prefix = idPrefix ?? `citation-list-${baseId.replace(/:/g, '')}`;
    return (
        <div className={cn('grid gap-0.5', className)}>
            <AnimatePresence mode="popLayout">
                {citations.map((citation, index) => (
                    <motion.div
                        layout="position"
                        key={citation.id}
                        initial={reduce ? { opacity: 1 } : { opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={reduce ? { opacity: 0 } : { opacity: 0, y: -3 }}
                        transition={reduce ? { duration: 0 } : { opacity: { duration: 0.18, ease: EASE_OUT }, y: SPRING_LAYOUT, layout: SPRING_LAYOUT }}
                    >
                        <CitationRow citation={citation} index={index + 1} idPrefix={prefix} />
                    </motion.div>
                ))}
            </AnimatePresence>
        </div>
    );
}

export function Citations({
    citations, title = 'Sources', open, defaultOpen = false, onOpenChange, idPrefix, className,
}: {
    citations: CitationItem[]; title?: ReactNode; open?: boolean; defaultOpen?: boolean;
    onOpenChange?: (open: boolean) => void; idPrefix?: string; className?: string;
}) {
    const reduce = useReducedMotion() ?? false;
    const baseId = useId();
    const contentId = `${baseId}-content`;
    const prefix = idPrefix ?? `citation-${baseId.replace(/:/g, '')}`;
    const [internalOpen, setInternalOpen] = useState(defaultOpen);
    const isOpen = open ?? internalOpen;
    const setOpen = useCallback((next: boolean) => {
        if (open === undefined) setInternalOpen(next);
        onOpenChange?.(next);
    }, [onOpenChange, open]);

    return (
        <div className={cn('w-full text-[13px]', className)}>
            <button
                type="button"
                aria-expanded={isOpen}
                aria-controls={contentId}
                onClick={() => setOpen(!isOpen)}
                className="group -ml-1 flex min-h-8 items-center gap-2 rounded-lg px-1 text-left text-muted outline-none transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-subtle"
            >
                <BookOpen size={15} strokeWidth={1.5} />
                <span className="font-medium">{title}</span>
                <span className="rounded-full bg-surface-hover px-1.5 py-0.5 text-[10px] font-semibold tabular-nums">{citations.length}</span>
                <motion.span aria-hidden="true" animate={{ rotate: isOpen ? 180 : 0 }} transition={reduce ? { duration: 0 } : SPRING_SWAP} className="text-muted/60 inline-flex">
                    <ChevronDown size={13} />
                </motion.span>
            </button>
            <motion.div
                id={contentId}
                aria-hidden={!isOpen}
                initial={false}
                animate={reduce ? { opacity: isOpen ? 1 : 0 } : { opacity: isOpen ? 1 : 0, clipPath: isOpen ? 'inset(0 0 0% 0)' : 'inset(0 0 100% 0)', y: isOpen ? 0 : -4 }}
                transition={{ duration: reduce ? 0 : isOpen ? 0.22 : 0.14, ease: EASE_OUT }}
                className="overflow-hidden"
                style={{ height: isOpen ? 'auto' : 0, pointerEvents: isOpen ? undefined : 'none', transformOrigin: 'top' }}
            >
                <CitationList citations={citations} idPrefix={prefix} className="mt-1" />
            </motion.div>
        </div>
    );
}
