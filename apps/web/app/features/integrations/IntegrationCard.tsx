import Link from 'next/link';
import { Badge } from '@repo/ui/badge';
import { Card } from '@repo/ui/card';

import { agentPath } from '../../components/layout/agentRoute';
import { type Integration, integrationBadgeLabel } from './catalog';

export function IntegrationCard({ item, agentId }: { item: Integration; agentId: string }) {
    const badgeLabel = integrationBadgeLabel(item);

    return (
        <Card className="flex flex-col justify-between shadow-sm transition-all duration-200 hover:border-subtle">
            <div>
                <div className="flex items-start justify-between gap-3 mb-3.5">
                    <div className="w-10 h-10 rounded-lg bg-surface-hover border border-ghost flex items-center justify-center p-2 shrink-0">
                        <img src={item.icon} alt={item.name} className="w-full h-full object-contain" />
                    </div>
                    {badgeLabel ? <Badge tone="neutral">{badgeLabel}</Badge> : null}
                </div>
                <h3 className="text-sm font-semibold text-foreground mb-1">{item.name}</h3>
                <p className="text-xs text-muted leading-relaxed line-clamp-3 mb-5 font-normal">
                    {item.description}
                </p>
            </div>
            <div className="pt-2 border-t border-ghost/40">
                {item.built ? (
                    <Link
                        href={`${agentPath(agentId, 'integrations')}/${item.id}`}
                        className="block w-full py-1.5 px-3 rounded-lg border border-ghost bg-surface-hover hover:bg-surface-hover/60 text-foreground text-xs font-semibold transition-colors text-center"
                    >
                        Install
                    </Link>
                ) : (
                    <p className="text-[11px] text-muted text-center py-1.5">
                        {item.availabilityNote ?? 'Coming soon — not available yet.'}
                    </p>
                )}
            </div>
        </Card>
    );
}
