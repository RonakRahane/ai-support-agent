'use client';

import { Card } from '@repo/ui/card';
import { useRef, useState } from 'react';
import { Loader2, Upload } from '../glyphs';

import { IngestionProgressLine } from '../IngestionProgressLine';

interface Props {
    uploading: boolean;
    notice: string | null;
    indexing: string[];
    onFiles: (files: FileList | null) => void;
    onSettled: (sourceId: string) => void;
}

export function UploadPanel({ uploading, notice, indexing, onFiles, onSettled }: Props) {
    const [dragActive, setDragActive] = useState(false);
    const input = useRef<HTMLInputElement>(null);

    return (
        <Card as="section" padding="lg">
            <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-foreground mb-4">Add files</h2>

            <input
                ref={input}
                type="file"
                accept=".pdf,.txt,.md,.markdown"
                multiple
                className="hidden"
                onChange={(e) => onFiles(e.target.files)}
            />

            {/* A button, so the drop area also opens the picker from the keyboard. */}
            <button
                type="button"
                className={`w-full border border-dashed rounded-xl py-10 flex flex-col items-center gap-2.5 transition-colors duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
                    dragActive
                        ? 'border-foreground bg-surface-hover'
                        : 'border-ghost bg-surface hover:border-subtle hover:bg-surface-hover/50'
                }`}
                onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => { e.preventDefault(); setDragActive(false); onFiles(e.dataTransfer.files); }}
                onClick={() => input.current?.click()}
            >
                {uploading ? (
                    <Loader2 size={18} className="text-muted animate-spin" />
                ) : (
                    <Upload size={18} className="text-muted" />
                )}
                <span className="text-[13px] text-foreground font-medium">
                    {uploading ? 'Uploading…' : <>Drop files here, or <span className="underline underline-offset-2">choose files</span></>}
                </span>
                <span className="text-[12px] text-muted">PDF, Markdown or plain text</span>
            </button>

            <p className="mt-3 text-[12px] leading-relaxed text-muted">
                Before uploading a PDF, check that you can select its text. Scanned pages have no text to read;
                we will list any pages we could not read.
            </p>

            {notice && (
                <div className={`mt-3 px-3 py-2 rounded-xl text-xs border ${
                    notice.startsWith('✗')
                        ? 'bg-danger/10 border-danger/20 text-danger'
                        : 'bg-surface-hover border-ghost text-muted'
                }`}>
                    {notice}
                </div>
            )}

            {indexing.map((id) => (
                <IngestionProgressLine key={id} sourceId={id} onDone={() => onSettled(id)} />
            ))}
        </Card>
    );
}
