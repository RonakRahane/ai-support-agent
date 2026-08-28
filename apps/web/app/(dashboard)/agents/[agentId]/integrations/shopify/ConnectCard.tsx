'use client';

import { useState } from 'react';
import { Plug } from '../../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Input, Select } from '@repo/ui/field';

export function ConnectCard({
    disabled,
    connecting,
    agents,
    selectedAgentId,
    onAgentChange,
    onConnect,
}: {
    disabled: boolean;
    connecting: boolean;
    agents: { id: string; name: string }[];
    selectedAgentId: string;
    onAgentChange: (id: string) => void;
    onConnect: (shopDomain: string) => void;
}) {
    const [shopDomain, setShopDomain] = useState('');

    return (
        <Card>
            <h2 className="text-sm font-semibold mb-1">Connect a store</h2>
            <p className="text-xs text-muted mb-4">
                You&apos;ll be taken to Shopify to approve read-only access.
            </p>

            <div className="flex flex-col sm:flex-row gap-2">
                <Input
                    className="flex-1"
                    type="text"
                    value={shopDomain}
                    onChange={(e) => setShopDomain(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && !disabled && onConnect(shopDomain)}
                    placeholder="acme.myshopify.com"
                    aria-label="Store domain"
                    disabled={disabled}
                />
                {agents.length > 0 && (
                    <Select
                        value={selectedAgentId}
                        onChange={(e) => onAgentChange(e.target.value)}
                        disabled={disabled}
                        aria-label="Agent this store answers for"
                        options={[
                            { value: '', label: 'All / Default Agent' },
                            ...agents.map((agent) => ({ value: agent.id, label: agent.name })),
                        ]}
                    />
                )}
                <Button
                    onClick={() => onConnect(shopDomain)}
                    disabled={disabled}
                    loading={connecting}
                    icon={<Plug className="w-4 h-4" />}
                >
                    {connecting ? 'Redirecting…' : 'Connect'}
                </Button>
            </div>
        </Card>
    );
}
