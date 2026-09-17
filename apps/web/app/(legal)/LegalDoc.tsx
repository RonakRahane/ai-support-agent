import type { ReactNode } from 'react';
import { LEGAL } from '../lib/legal';

export interface DocSection {
    id: string;
    title: string;
}

export function LegalDoc({
    title,
    intro,
    summary,
    sections,
    children,
}: {
    title: string;
    intro: ReactNode;
    summary: ReactNode[];
    sections: DocSection[];
    children: ReactNode;
}) {
    return (
        <article>
            <h1 className="text-[32px] font-semibold leading-tight tracking-[-0.02em] text-foreground">{title}</h1>
            <p className="mt-3 text-[13px] text-muted">Last updated {LEGAL.lastUpdated}</p>
            <div className="mt-8 text-[14px] leading-7 text-foreground/80">{intro}</div>

            <aside className="mt-8 rounded-xl border border-ghost bg-card p-5 sm:p-6">
                <h2 className="text-[16px] font-semibold text-foreground">The short version</h2>
                <ul className="mt-3 space-y-2 text-[14px] leading-relaxed text-foreground/80">
                    {summary.map((line, i) => (
                        <li key={i} className="flex gap-2.5">
                            <span aria-hidden className="mt-[9px] size-1.5 shrink-0 rounded-full bg-foreground/40" />
                            <span>{line}</span>
                        </li>
                    ))}
                </ul>
            </aside>

            <nav aria-label="Contents" className="mt-10">
                <h2 className="text-[13px] font-medium text-muted">Contents</h2>
                <ol className="mt-3 grid gap-x-8 gap-y-1.5 text-[14px] sm:grid-cols-2">
                    {sections.map((s, i) => (
                        <li key={s.id}>
                            <a href={`#${s.id}`} className="text-foreground/80 transition-colors hover:text-foreground">
                                <span className="mr-2 tabular-nums text-muted">{i + 1}.</span>
                                {s.title}
                            </a>
                        </li>
                    ))}
                </ol>
            </nav>

            <div className="mt-4">{children}</div>
        </article>
    );
}

export function Section({ id, n, title, children }: { id: string; n: number; title: string; children: ReactNode }) {
    return (
        <section id={id} className="scroll-mt-8 border-t border-ghost pt-10 mt-10">
            <h2 className="text-[20px] font-semibold tracking-[-0.01em] text-foreground">
                <span className="mr-2.5 tabular-nums text-muted">{n}.</span>
                {title}
            </h2>
            <div className="mt-4 space-y-4 text-[14px] leading-7 text-foreground/80">{children}</div>
        </section>
    );
}

export function Sub({ title, children }: { title: string; children: ReactNode }) {
    return (
        <div className="space-y-3 pt-2">
            <h3 className="text-[16px] font-semibold text-foreground">{title}</h3>
            {children}
        </div>
    );
}

export function List({ items }: { items: ReactNode[] }) {
    return (
        <ul className="space-y-2 pl-1">
            {items.map((item, i) => (
                <li key={i} className="flex gap-2.5">
                    <span aria-hidden className="mt-[11px] size-1 shrink-0 rounded-full bg-foreground/50" />
                    <span>{item}</span>
                </li>
            ))}
        </ul>
    );
}

export function Strong({ children }: { children: ReactNode }) {
    return <strong className="font-semibold text-foreground">{children}</strong>;
}

export function Mail() {
    return (
        <a href={`mailto:${LEGAL.contactEmail}`} className="font-medium text-foreground underline underline-offset-2">
            {LEGAL.contactEmail}
        </a>
    );
}

export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
    return (
        <>
            <div className="hidden overflow-hidden rounded-xl border border-ghost sm:block">
                <table className="w-full border-collapse text-left text-[13px] leading-relaxed">
                    <thead>
                        <tr className="border-b border-ghost bg-surface-hover/60">
                            {head.map((h) => (
                                <th key={h} scope="col" className="px-4 py-2.5 font-medium text-foreground">{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((row, i) => (
                            <tr key={i} className="border-b border-ghost last:border-0 align-top">
                                {row.map((cell, j) => (
                                    <td key={j} className={`px-4 py-3 ${j === 0 ? 'font-medium text-foreground' : 'text-foreground/80'}`}>{cell}</td>
                                ))}
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <div className="divide-y divide-ghost rounded-xl border border-ghost sm:hidden">
                {rows.map((row, i) => (
                    <dl key={i} className="space-y-1.5 px-4 py-3 text-[13px] leading-relaxed">
                        <dt className="font-medium text-foreground">{row[0]}</dt>
                        {row.slice(1).map((cell, j) => (
                            <dd key={j} className="text-foreground/80">
                                {head.length > 2 && <span className="text-muted">{head[j + 1]}: </span>}
                                {cell}
                            </dd>
                        ))}
                    </dl>
                ))}
            </div>
        </>
    );
}
