import type { ReactNode } from 'react';
import { Card } from '@repo/ui/card';
import { groupScope, statusLabel, type SignalGroup, type SignalItem, type SignalStatus } from './signals';

export const DOT: Record<SignalStatus, string> = {
    ok: 'bg-success',
    warning: 'bg-warning',
    critical: 'bg-danger',
    informational: 'bg-muted/50',
    unknown: 'border border-muted/60',
};

const TEXT: Record<SignalStatus, string> = {
    ok: 'text-success',
    warning: 'text-warning',
    critical: 'text-danger',
    informational: 'text-muted',
    unknown: 'text-muted',
};

export function Section({ title, meta, urgent, children }: {
    title: string; meta?: string; urgent?: boolean; children: ReactNode;
}) {
    return (
        <section>
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
                <h3 className={`text-[13px] font-semibold ${urgent ? 'text-danger' : 'text-foreground'}`}>{title}</h3>
                {meta && <p className="text-[12px] tabular-nums text-muted">{meta}</p>}
            </div>
            {children}
        </section>
    );
}

export function Signals({ groups, footnote }: { groups: SignalGroup[]; footnote: ReactNode }) {
    return (
        <div className="space-y-6">
            {groups.map((group) => (
                <Section
                    key={group.id}
                    title={group.title}
                    meta={`${group.attention
                        ? `${group.attention} need${group.attention === 1 ? 's' : ''} attention`
                        : `${group.items.length} ${group.items.length === 1 ? 'signal' : 'signals'}`} · ${groupScope(group.items)}`}
                >
                    <SignalCards items={group.items} />
                </Section>
            ))}
            <p className="text-[11px] leading-relaxed text-muted">{footnote}</p>
        </div>
    );
}

export function SignalCards({ items }: { items: SignalItem[] }) {
    return (
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {items.map((item) => <SignalCard key={item.key} item={item} />)}
        </ul>
    );
}

function SignalCard({ item }: { item: SignalItem }) {
    const edge = item.status === 'critical' ? 'border-danger/50' : item.status === 'warning' ? 'border-warning/50' : '';
    return (
        <Card as="li" className={`flex min-w-0 flex-col gap-2 ${edge} ${item.status === 'unknown' ? 'opacity-70' : ''}`}>
            <div className="flex items-start justify-between gap-3">
                <p className="min-w-0 text-[13px] font-medium text-foreground">
                    {item.title}
                    {item.qualifier && <span className="ml-1.5 font-mono text-[11px] font-normal text-muted">{item.qualifier}</span>}
                </p>
                <span className={`inline-flex shrink-0 items-center gap-1.5 text-[11px] font-medium ${TEXT[item.status]}`}>
                    <span className={`h-1.5 w-1.5 rounded-full ${DOT[item.status]}`} aria-hidden />
                    {statusLabel(item.status)}
                </span>
            </div>
            <p className="text-[20px] font-semibold leading-none tabular-nums text-foreground">{item.value}</p>
            {item.detail && <p className="text-[12px] leading-relaxed text-muted">{item.detail}</p>}
            <p className="mt-auto truncate pt-1 font-mono text-[10px] text-muted/70" title={item.series}>{item.series}</p>
        </Card>
    );
}
