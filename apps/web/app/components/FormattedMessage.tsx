'use client';

// Writes no raw HTML; links appear only for http(s) addresses.

import { Fragment } from 'react';
import type { InlineSpan, MessageBlock } from '../features/testing/markdown';
import { messageBlocks } from '../features/testing/markdown';

function Inline({ spans }: { spans: InlineSpan[] }) {
    return (
        <>
            {spans.map((span, i) => {
                if (span.kind === 'strong') return <strong key={i} className="font-semibold text-foreground">{span.text}</strong>;
                if (span.kind === 'em') return <em key={i} className="italic text-foreground/90">{span.text}</em>;
                if (span.kind === 'code') return <code key={i} className="font-mono text-xs px-1 py-0.5 rounded bg-surface-hover text-foreground">{span.text}</code>;
                if (span.kind === 'link') return <a key={i} href={span.href} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2 text-foreground">{span.text}</a>;
                return <Fragment key={i}>{span.text}</Fragment>;
            })}
        </>
    );
}

function Table({ block }: { block: Extract<MessageBlock, { kind: 'table' }> }) {
    return (
        <div className="my-3 overflow-x-auto rounded-xl border border-ghost bg-card/40 shadow-sm">
            <table className="w-full text-left text-xs border-collapse">
                <thead>
                    <tr className="border-b border-ghost bg-surface/80">
                        {block.header.map((cell, cIdx) => (
                            <th key={cIdx} className={`px-3.5 py-2.5 font-semibold text-foreground border-r border-ghost/40 last:border-r-0 ${block.numeric[cIdx] ? 'text-right' : ''}`}>
                                <Inline spans={cell} />
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {block.rows.map((row, rIdx) => (
                        <tr key={rIdx} className="border-b border-ghost/40 last:border-b-0 hover:bg-surface/60 transition-colors">
                            {row.map((cell, cIdx) => (
                                <td key={cIdx} className={`px-3.5 py-2 border-r border-ghost/30 last:border-r-0 font-sans ${block.numeric[cIdx] ? 'text-right tabular-nums text-foreground' : 'text-muted/90'}`}>
                                    <Inline spans={cell} />
                                </td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

type Size = 'md' | 'sm';

const TEXT: Record<Size, string> = { md: 'text-[14px]', sm: 'text-[13px]' };

function Block({ block, size }: { block: MessageBlock; size: Size }) {
    switch (block.kind) {
        case 'list': {
            const Tag = block.ordered ? 'ol' : 'ul';
            return (
                <Tag className={`space-y-1.5 my-2 ${TEXT[size]} ${block.ordered ? 'list-decimal' : 'list-disc'}`}>
                    {block.items.map((item) => (
                        <li
                            key={item.key}
                            className={`text-foreground/90 font-normal leading-relaxed pl-1 ${item.depth > 0 ? 'list-[circle]' : ''}`}
                            style={{ marginLeft: `${16 + item.depth * 18}px` }}
                        >
                            <Inline spans={item.spans} />
                        </li>
                    ))}
                </Tag>
            );
        }
        case 'table':
            return <Table block={block} />;
        case 'blank':
            return <div className="h-2" />;
        case 'heading':
            return block.level === 4 ? (
                <h4 className="text-[13px] font-semibold text-foreground mt-2 mb-0.5"><Inline spans={block.spans} /></h4>
            ) : block.level === 3 ? (
                <h3 className="text-[14px] font-semibold text-foreground mt-3 mb-1"><Inline spans={block.spans} /></h3>
            ) : (
                <h2 className="text-[14px] font-semibold text-foreground mt-3 mb-1"><Inline spans={block.spans} /></h2>
            );
        case 'paragraph':
            return <p className={`${TEXT[size]} text-foreground leading-relaxed my-1`}><Inline spans={block.spans} /></p>;
    }
}

export function FormattedMessage({ content, size = 'md' }: { content: string; size?: Size }) {
    const blocks = messageBlocks(content);
    if (!blocks) return null;

    return (
        <div className="space-y-1">
            {blocks.map((block) => (
                <Block key={block.key} block={block} size={size} />
            ))}
        </div>
    );
}
