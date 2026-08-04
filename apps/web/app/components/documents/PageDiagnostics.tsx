'use client';

import { AlertTriangle, FileWarning, ScanLine, Table2 } from '../glyphs';
import { Badge } from '@repo/ui/badge';
import type { Tone } from '@repo/ui/tone';

import type { PageReport } from '../../lib/api';

interface Band {
    key: 'read_pages' | 'ocr_pages' | 'blank_pages' | 'unreadable_pages';
    tone: Tone;
    label: string;
    note: string;
}

const BANDS: Band[] = [
    {
        key: 'read_pages',
        tone: 'success',
        label: 'Read',
        note: 'Text came straight out of the file and is searchable.',
    },
    {
        key: 'ocr_pages',
        tone: 'info',
        label: 'Recovered by OCR',
        note: 'No text layer, so the words were recognised from the image. Worth spot-checking: OCR misreads numbers more often than letters.',
    },
    {
        key: 'blank_pages',
        tone: 'neutral',
        label: 'Blank',
        note: 'Nothing on the page. Usually a separator or the back of a duplex scan, and nothing is missing.',
    },
    {
        key: 'unreadable_pages',
        tone: 'danger',
        label: 'Could not be read',
        note: 'Scanned images that OCR could not make out. Whatever is on these pages is not searchable — replace them with a text-based version and retry.',
    },
];

export function PageDiagnostics({ pages }: { pages: PageReport }) {
    const bands = BANDS.filter((band) => pages[band.key].length > 0);

    return (
        <div className="space-y-3">
            {pages.summary && (
                <p className="text-[13px] text-foreground leading-relaxed max-w-3xl">
                    {pages.summary}
                </p>
            )}

            <ul className="space-y-2">
                {bands.map((band) => {
                    const numbers = pages[band.key];
                    return (
                        <li key={band.key} className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                            <Badge tone={band.tone}>
                                {band.label} · {numbers.length}
                            </Badge>
                            <span className="text-[12px] text-foreground font-medium">
                                {numbers.length === 1 ? 'page' : 'pages'} {pages.labels[band.key]}
                            </span>
                            <span className="text-[12px] text-muted">{band.note}</span>
                        </li>
                    );
                })}
            </ul>

            {pages.table_count > 0 && (
                <p className="flex items-start gap-2 text-[12px] text-muted">
                    <Table2 size={13} className="mt-0.5 shrink-0" />
                    <span>
                        {pages.table_count} {pages.table_count === 1 ? 'table' : 'tables'} kept as
                        tables on {pages.pages_with_tables.length === 1 ? 'page' : 'pages'}{' '}
                        {pages.labels.pages_with_tables}.
                    </span>
                </p>
            )}

            {pages.unreadable_pages.length > 0 && (
                <p className="flex items-start gap-2 text-[12px] text-danger">
                    <ScanLine size={13} className="mt-0.5 shrink-0" />
                    <span>
                        Retrying will not fix {pages.unreadable_pages.length === 1 ? 'this page' : 'these pages'}.
                        Upload a text-based version rather than a scan, or paste the text as a separate source.
                    </span>
                </p>
            )}
        </div>
    );
}

export function NoPageRecord({ sourceType }: { sourceType: string }) {
    return (
        <p className="flex items-start gap-2 text-[12px] text-muted">
            <FileWarning size={13} className="mt-0.5 shrink-0" />
            <span>
                {sourceType === 'url'
                    ? 'Web pages are read as a whole, so there is no page-by-page record.'
                    : 'This document has no page-by-page record. Retry it to create one.'}
            </span>
        </p>
    );
}

export function FailureReason({ reason }: { reason: string }) {
    return (
        <p className="flex items-start gap-2 text-[13px] text-danger leading-relaxed max-w-3xl">
            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
            <span>{reason}</span>
        </p>
    );
}
