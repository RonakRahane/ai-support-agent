'use client';

import { Suspense } from 'react';
import { AlertTriangle, CheckCircle2, RefreshCw, Store } from '../../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import type { ShopifyConnectionsResponse } from '../../../../../lib/api';
import { useAgent } from '../../../../../components/layout/AgentContext';
import { useShopifyConnections } from '../../../../../features/integrations/useShopifyConnections';
import { Banner } from './Banner';
import { ConnectCard } from './ConnectCard';
import { ConnectionRow, type ConnectionRowProps } from './ConnectionRow';
import { PermissionsNote } from './PermissionsNote';

// useSearchParams needs a Suspense boundary, or the route fails to prerender at build time.
export default function ShopifyPage() {
    return (
        <Suspense fallback={<Loading pad="py-20" />}>
            <ShopifyPageContent />
        </Suspense>
    );
}

function ShopifyPageContent() {
    const { agents } = useAgent();
    const {
        data, loading, connecting, busyId, error, notice,
        selectedAgentId, setSelectedAgentId, setError, setNotice,
        load, connect, reconnect, rebind, check, refresh,
        pendingDisconnect, askToDisconnect, cancelDisconnect, confirmDisconnect,
    } = useShopifyConnections();

    return (
        <div className="flex flex-col h-full">
            <div className="flex-1 overflow-y-auto p-6 space-y-4 sm:space-y-6 max-w-4xl">
                <header>
                    <h2 className="text-[14px] font-medium tracking-tight text-foreground">Shopify</h2>
                    <p className="text-sm text-muted mt-1">
                        Connect your store so the agent can answer order status, shipping, and
                        stock questions from live data instead of guessing.
                    </p>
                </header>

                {notice && (
                    <Banner tone="success" icon={CheckCircle2} onDismiss={() => setNotice(null)}>
                        {notice}
                    </Banner>
                )}
                {error && (
                    <Banner tone="danger" icon={AlertTriangle} onDismiss={() => setError(null)}>
                        {error}
                    </Banner>
                )}

                {loading ? (
                    <Loading />
                ) : (
                    <>
                        <ServerStateBanners data={data} />

                        <ConnectCard
                            disabled={!data?.configured || connecting}
                            connecting={connecting}
                            agents={agents}
                            selectedAgentId={selectedAgentId}
                            onAgentChange={setSelectedAgentId}
                            onConnect={connect}
                        />

                        <ConnectedStores
                            data={data}
                            agents={agents}
                            busyId={busyId}
                            onReload={load}
                            rowHandlers={{
                                onDisconnect: askToDisconnect,
                                onReconnect: reconnect,
                                onRebind: rebind,
                                onCheck: check,
                                onRefreshKnowledge: refresh,
                            }}
                        />

                        <PermissionsNote />
                    </>
                )}
            </div>

            <Dialog
                open={pendingDisconnect !== null}
                onClose={cancelDisconnect}
                title={`Disconnect ${pendingDisconnect?.shop_domain ?? 'this store'}?`}
            >
                <p>
                    The agent will stop answering order, shipping and stock questions for this store,
                    and the policies imported from it are removed from its knowledge base. Reconnecting
                    later imports them again.
                </p>
                <DialogActions>
                    <Button onClick={cancelDisconnect}>Keep it connected</Button>
                    <Button variant="danger" onClick={() => void confirmDisconnect()}>
                        Disconnect the store
                    </Button>
                </DialogActions>
            </Dialog>
        </div>
    );
}

function ConnectedStores({
    data,
    agents,
    busyId,
    onReload,
    rowHandlers,
}: {
    data: ShopifyConnectionsResponse | null;
    agents: { id: string; name: string }[];
    busyId: string | null;
    onReload: () => void;
    rowHandlers: Omit<ConnectionRowProps, 'connection' | 'agents' | 'busy'>;
}) {
    return (
        <section className="space-y-3">
            <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold">Connected stores</h2>
                <Button
                    variant="ghost"
                    size="sm"
                    onClick={onReload}
                    icon={<RefreshCw className="w-3.5 h-3.5" />}
                >
                    Refresh
                </Button>
            </div>

            {!data ? (
                <ErrorState
                    message="Your connected stores could not be loaded."
                    detail="This does not mean none are connected — the list did not come back from the server."
                    onRetry={onReload}
                />
            ) : data.connections.length === 0 ? (
                <EmptyState
                    icon={<Store className="w-6 h-6" />}
                    title="No stores connected"
                    description="Connect a store above to enable order and product lookups."
                />
            ) : (
                <div className="space-y-2">
                    {data.connections.map((connection) => (
                        <ConnectionRow
                            key={connection.id}
                            connection={connection}
                            agents={agents}
                            busy={busyId === connection.id}
                            {...rowHandlers}
                        />
                    ))}
                </div>
            )}
        </section>
    );
}

function ServerStateBanners({ data }: { data: ShopifyConnectionsResponse | null }) {
    const active = data?.connections.filter((c) => c.status === 'active') ?? [];

    return (
        <>
            {data && !data.configured && (
                <Banner tone="warning" icon={AlertTriangle}>
                    Connecting a Shopify store is not available right now. That needs
                    setting up on our side — there is nothing to change in your account.
                </Banner>
            )}

            {data?.configured && !data.commerce_tools_enabled && active.length > 0 && (
                <Banner tone="warning" icon={AlertTriangle}>
                    Your store is connected, but commerce tools are turned off on our
                    side, so the agent will not use live store data yet. There is
                    nothing to change in your store.
                </Banner>
            )}
        </>
    );
}
