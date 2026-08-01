'use client';

import { ArrowRight, BarChart3, MoreHorizontal, Play, Settings, Trash2 } from '../../components/glyphs';
import { formatElapsed } from '../../features/testing/conversation';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { IconButton } from '@repo/ui/icon-button';
import { MenuItem, MenuPanel, MenuSeparator, useMenu } from '@repo/ui/menu';
import type { Agent } from '../../components/layout/AgentContext';
import type { AgentSection } from '../../components/layout/agentRoute';
import { modelName } from '../../features/agents/models';
import { useModelNames } from '../../features/agents/useModelNames';

export function AgentCard({
    agent,
    onOpen,
    onDelete,
}: {
    agent: Agent;
    onOpen: (agent: Agent, section?: AgentSection) => void;
    onDelete: (id: string) => void;
}) {
    const model = modelName(agent.model, useModelNames());
    return (
        <Card
            className="group relative flex cursor-pointer flex-col justify-between p-4 sm:p-5 transition-colors duration-200 hover:border-subtle"
            onClick={() => onOpen(agent)}
        >
            <div className="space-y-5">
                <div className="min-w-0">
                    <h3 className="text-[16px] font-semibold text-foreground tracking-[-0.01em] truncate">
                        {agent.name}
                    </h3>
                    {model && (
                        <p className="mt-0.5 text-[12px] text-muted truncate" title={agent.model ?? undefined}>
                            {model}
                        </p>
                    )}
                </div>

                {agent.description && (
                    <p className="text-[13px] text-muted leading-relaxed line-clamp-2">{agent.description}</p>
                )}

                <AgentMetrics agent={agent} />
            </div>

            <CardActions agent={agent} onOpen={onOpen} onDelete={onDelete} />
        </Card>
    );
}

function CardActions({
    agent,
    onOpen,
    onDelete,
}: {
    agent: Agent;
    onOpen: (agent: Agent, section?: AgentSection) => void;
    onDelete: (id: string) => void;
}) {
    const menu = useMenu();

    return (
        <div className="mt-5 pt-4 flex items-center justify-between border-t">
            <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                <Button variant="ghost" size="sm" icon={<Play size={13} />} onClick={() => onOpen(agent, 'playground')} title="Try it in the Playground">
                    Test
                </Button>
                <Button variant="ghost" size="sm" icon={<BarChart3 size={13} />} onClick={() => onOpen(agent, 'analytics')} title="Open analytics">
                    Analytics
                </Button>
            </div>

            <div ref={menu.containerRef} className="relative" onClick={(e) => e.stopPropagation()}>
                <IconButton
                    {...menu.triggerProps}
                    label={`More actions for ${agent.name}`}
                    bordered
                    icon={<MoreHorizontal size={14} />}
                />

                {menu.open && (
                    <MenuPanel {...menu.panelProps} align="right" label={`Actions for ${agent.name}`}>
                        <MenuItem
                            icon={<ArrowRight size={13} />}
                            onClick={() => { menu.close(); onOpen(agent, 'analytics'); }}
                        >
                            Overview
                        </MenuItem>
                        <MenuItem
                            icon={<Settings size={13} />}
                            onClick={() => { menu.close(); onOpen(agent, 'settings'); }}
                        >
                            Settings
                        </MenuItem>
                        <MenuSeparator />
                        <MenuItem
                            icon={<Trash2 size={13} />}
                            tone="danger"
                            onClick={() => { menu.close(); onDelete(agent.id); }}
                        >
                            Delete agent
                        </MenuItem>
                    </MenuPanel>
                )}
            </div>
        </div>
    );
}

function AgentMetrics({ agent }: { agent: Agent }) {
    // null means not recorded and shows a dash; a 0 from the server prints as 0.
    const figures: { label: string; value: string | null }[] = [
        { label: 'Questions', value: agent.messageCount.toLocaleString('en-US') },
        { label: 'Answered', value: agent.answerRate === null ? null : `${agent.answerRate}%` },
        { label: 'Reply time', value: agent.avgLatencyMs === null ? null : formatElapsed(agent.avgLatencyMs) },
    ];
    return (
        <dl className="grid grid-cols-3 border-t pt-4">
            {figures.map((f, i) => (
                <div key={f.label} className={i === 0 ? 'pr-4' : 'pl-4 border-l'}>
                    <dt className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{f.label}</dt>
                    <dd className="mt-1 text-[16px] font-semibold tabular-nums text-foreground">
                        {f.value === null ? <span className="text-subtle font-normal">—</span> : f.value}
                    </dd>
                </div>
            ))}
        </dl>
    );
}
