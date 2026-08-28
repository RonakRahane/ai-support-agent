'use client';

// A store with no agent serves lookups for every agent but has nowhere to import its policies.

import { Select } from '@repo/ui/field';
import type { ShopifyConnection } from '../../../../../lib/api';

export function AgentBinding({
    connection,
    agents,
    disabled,
    onChange,
}: {
    connection: ShopifyConnection;
    agents: { id: string; name: string }[];
    disabled: boolean;
    onChange: (connection: ShopifyConnection, agentId: string | null) => void;
}) {
    const bound = connection.agent_id ?? '';

    const options = [
        { value: '', label: 'Not assigned to an agent' },
        ...agents.map((agent) => ({ value: agent.id, label: agent.name })),
    ];

    return (
        <Select
            className="mt-3"
            id={`agent-${connection.id}`}
            label="Answers for"
            value={bound}
            disabled={disabled}
            onChange={(e) => onChange(connection, e.target.value || null)}
            options={options}
            selectClassName="sm:w-72"
            hint={bound
                ? undefined
                : 'Any of your agents can use this store for order and product lookups. Its policies are not imported into a knowledge base until you choose one.'}
        />
    );
}
