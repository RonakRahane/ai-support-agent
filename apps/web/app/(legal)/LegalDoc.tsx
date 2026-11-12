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
        <article className="text-[#262626]">
            <h1 className="text-[32px] font-semibold leading-tight tracking-[-0.02em] text-[#262626]">{title}</h1>
            <p className="mt-3 text-[13px] text-[#262626]/60">Last updated {LEGAL.lastUpdated}</p>
            <div className="mt-8 text-[14px] leading-7 text-[#262626]/85">{intro}</div>

            <aside className="mt-8 rounded-xl border border-[#262626]/15 bg-[#e9eae5] p-5 sm:p-6">
                <h2 className="text-[15px] font-semibold text-[#262626]">The short version</h2>
                <ul className="mt-3 space-y-2 text-[14px] leading-relaxed text-[#262626]/85">
                    {summary.map((line, i) => (
                        <li key={i} className="flex items-start gap-2.5">
                            <span aria-hidden className="mt-2 size-1.5 shrink-0 rounded-full bg-[#262626]/35" />
                            <span>{line}</span>
                        </li>
                    ))}
                </ul>
            </aside>

            <nav aria-label="Contents" className="mt-10">
                <h2 className="font-mono text-[12px] font-medium uppercase tracking-wider text-[#262626]/60">Contents</h2>
                <ol className="mt-3 grid gap-x-8 gap-y-1.5 text-[14px] sm:grid-cols-2">
                    {sections.map((s, i) => (
                        <li key={s.id}>
                            <a href={`#${s.id}`} className="text-[#262626]/75 transition-colors hover:text-[#262626]">
                                <span className="mr-2 tabular-nums text-[#262626]/45">{i + 1}.</span>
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
        <section id={id} className="scroll-mt-8 border-t border-[#262626]/15 pt-10 mt-10">
            <h2 className="text-[20px] font-semibold tracking-[-0.01em] text-[#262626]">
                <span className="mr-2.5 tabular-nums text-[#262626]/45">{n}.</span>
                {title}
            </h2>
            <div className="mt-4 space-y-4 text-[14px] leading-7 text-[#262626]/85">{children}</div>
        </section>
    );
}

export function Sub({ title, children }: { title: string; children: ReactNode }) {
    return (
        <div className="space-y-3 pt-2">
            <h3 className="text-[15px] font-semibold text-[#262626]">{title}</h3>
            {children}
        </div>
    );
}

export function List({ items }: { items: ReactNode[] }) {
    return (
        <ul className="space-y-2 pl-1">
            {items.map((item, i) => (
                <li key={i} className="flex items-start gap-2.5">
                    <span aria-hidden className="mt-2.5 size-1 shrink-0 rounded-full bg-[#262626]/45" />
                    <span className="text-[#262626]/85">{item}</span>
                </li>
            ))}
        </ul>
    );
}

export function Strong({ children }: { children: ReactNode }) {
    return <strong className="font-semibold text-[#262626]">{children}</strong>;
}

export function Mail() {
    return (
        <a href={`mailto:${LEGAL.contactEmail}`} className="font-medium text-[#262626] underline underline-offset-4 transition-colors hover:text-black">
            {LEGAL.contactEmail}
        </a>
    );
}

export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
    return (
        <>
            {/* Desktop table */}
            <div className="hidden sm:block overflow-x-auto rounded-xl border border-[#262626]/15 bg-[#e9eae5]">
                <table className="w-full border-collapse text-left text-[13px] leading-relaxed">
                    <thead>
                        <tr className="border-b border-[#262626]/15 bg-[#262626]/[0.04]">
                            {head.map((h) => (
                                <th key={h} scope="col" className="px-4 py-2.5 font-medium text-[#262626]">{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((row, i) => (
                            <tr key={i} className="border-b border-[#262626]/10 last:border-0 align-top">
                                {row.map((cell, j) => (
                                    <td key={j} className={`px-4 py-3 ${j === 0 ? 'font-medium text-[#262626]' : 'text-[#262626]/80'}`}>{cell}</td>
                                ))}
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            <div className="sm:hidden divide-y divide-[#262626]/10 rounded-xl border border-[#262626]/15 bg-[#e9eae5]">
                {rows.map((row, i) => (
                    <dl key={i} className="space-y-1.5 px-4 py-3 text-[13px] leading-relaxed">
                        <dt className="font-medium text-[#262626]">{row[0]}</dt>
                        {row.slice(1).map((cell, j) => (
                            <dd key={j} className="text-[#262626]/80">
                                {head.length > 2 && <span className="text-[#262626]/50">{head[j + 1]}: </span>}
                                {cell}
                            </dd>
                        ))}
                    </dl>
                ))}
            </div>
        </>
    );
}
