'use client';

import { ExternalLink, Stethoscope, Trash2 } from '../../../../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { toneText } from '@repo/ui/tone';
import type { ShopifyConnection } from '../../../../../lib/api';
import {
    connectionStatus,
    verificationLine,
} from '../../../../../features/integrations/shopify';
import { AgentBinding } from './AgentBinding';
import { ReconnectBanner } from './ReconnectBanner';
import { ScopeWarning } from './ScopeWarning';
import { StoreKnowledge } from './StoreKnowledge';

export interface ConnectionRowProps {
    connection: ShopifyConnection;
    agents: { id: string; name: string }[];
    busy: boolean;
    onDisconnect: (connection: ShopifyConnection) => void;
    onReconnect: (connection: ShopifyConnection) => void;
    onRebind: (connection: ShopifyConnection, agentId: string | null) => void;
    onCheck: (connection: ShopifyConnection) => void;
    onRefreshKnowledge: (connection: ShopifyConnection) => void;
}

export function ConnectionRow(props: ConnectionRowProps) {
    const { connection, agents, busy } = props;
    const status = connectionStatus(connection.status);
    const verified = verificationLine(connection.last_verified_at);
    const live = connection.status !== 'revoked';
    const broken = connection.status === 'error' || connection.status === 'revoked';

    return (
        <div className="rounded-lg border border-ghost p-4">
            <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-sm font-medium truncate">
                            {connection.shop_name || connection.shop_domain}
                        </span>
                        <Badge tone={status.tone}>{status.label}</Badge>
                    </div>
                    <p className="text-xs text-muted mt-0.5">{connection.shop_domain}</p>
                    {live && (
                        <p className={`text-[11px] mt-0.5 ${toneText[verified.tone]}`}>
                            {verified.label}
                        </p>
                    )}
                    <ScopeList scopes={connection.scopes} />
                </div>

                <RowActions {...props} live={live} />
            </div>

            {broken && (
                <ReconnectBanner
                    connection={connection}
                    disabled={busy}
                    onReconnect={props.onReconnect}
                />
            )}
            {/* A note, not an error: the health check could not reach Shopify, which says nothing about the token. */}
            {!broken && connection.last_error && (
                <p className="text-xs text-muted mt-2">{connection.last_error}</p>
            )}

            <ScopeWarning gaps={connection.scope_gaps} />

            {live && (
                <>
                    <AgentBinding
                        connection={connection}
                        agents={agents}
                        disabled={busy}
                        onChange={props.onRebind}
                    />
                    <StoreKnowledge
                        connection={connection}
                        disabled={busy}
                        onRefresh={props.onRefreshKnowledge}
                    />
                </>
            )}
        </div>
    );
}

function ScopeList({ scopes }: { scopes: string[] }) {
    if (scopes.length === 0) return null;

    return (
        <div className="flex flex-wrap gap-1 mt-2">
            {scopes.map((scope) => (
                <span
                    key={scope}
                    className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-base border border-ghost text-muted"
                >
                    {scope}
                </span>
            ))}
        </div>
    );
}

function RowActions({
    connection,
    busy,
    live,
    onCheck,
    onDisconnect,
}: ConnectionRowProps & { live: boolean }) {
    return (
        <div className="flex items-center gap-1 shrink-0">
            <a
                href={`https://${connection.shop_domain}/admin`}
                target="_blank"
                rel="noopener noreferrer"
                className="p-2 rounded-lg text-muted hover:bg-base transition-colors"
                title="Open Shopify admin"
            >
                <ExternalLink className="w-4 h-4" />
            </a>
            {live && (
                <Button
                    variant="ghost"
                    size="sm"
                    disabled={busy}
                    onClick={() => onCheck(connection)}
                    icon={<Stethoscope className="w-3.5 h-3.5" />}
                    title="Ask Shopify whether this connection still works"
                >
                    Check now
                </Button>
            )}
            {/* Not gated on live: an uninstalled store is the row a merchant most needs to remove. */}
            <Button
                variant="danger"
                size="sm"
                disabled={busy}
                onClick={() => onDisconnect(connection)}
                icon={<Trash2 className="w-3.5 h-3.5" />}
                title={`Disconnect ${connection.shop_domain}`}
            >
                Disconnect
            </Button>
        </div>
    );
}
