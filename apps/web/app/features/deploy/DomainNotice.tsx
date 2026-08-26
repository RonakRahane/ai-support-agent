'use client';

import Link from 'next/link';
import { AlertTriangle, Globe } from '../../components/glyphs';
import { agentPath } from '../../components/layout/agentRoute';
import { useOrigins } from '../../(dashboard)/agents/[agentId]/settings/deploy/useOrigins';

export function DomainNotice({ agentId, compact = false }: { agentId: string; compact?: boolean }) {
    const { origins, loaded } = useOrigins(agentId);
    if (!loaded) return null;

    const manage = agentPath(agentId, 'settings', 'deploy');

    if (origins.length === 0) {
        return (
            <div
                role="status"
                className={`flex items-start gap-3 rounded-lg border border-danger/30 bg-danger/5 text-foreground ${compact ? 'px-3.5 py-3 text-[12px]' : 'px-4 py-3.5 text-[13px]'}`}
            >
                <AlertTriangle size={16} className="mt-0.5 shrink-0 text-danger" />
                <p className="leading-relaxed">
                    <span className="font-medium">No domain is registered, so this widget runs nowhere.</span>{' '}
                    <Link href={manage} className="font-medium underline underline-offset-2 hover:text-danger">
                        Register your domain
                    </Link>
                    .
                </p>
            </div>
        );
    }

    const shown = origins.slice(0, 3).join(', ');
    const more = origins.length - 3;
    return (
        <p className={`flex items-center gap-2 text-muted ${compact ? 'text-[12px]' : 'text-[13px]'}`}>
            <Globe size={14} className="shrink-0" />
            <span className="min-w-0 truncate">
                Runs on <span className="text-foreground">{shown}</span>{more > 0 ? ` and ${more} more` : ''}.{' '}
                <Link href={manage} className="underline underline-offset-2 hover:text-foreground">Manage domains</Link>
            </span>
        </p>
    );
}
