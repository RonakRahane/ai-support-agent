'use client';

import type { Agent } from '../../components/layout/AgentContext';
import { modelName } from '../../features/agents/models';
import { useModelNames } from '../../features/agents/useModelNames';

export function AgentRow({ agent, onOpen }: { agent: Agent; onOpen: (agent: Agent) => void }) {
    const model = modelName(agent.model, useModelNames());
    return (
        <div
            onClick={() => onOpen(agent)}
            className="flex items-center justify-between p-4 hover:bg-surface-hover/50 cursor-pointer transition-colors"
        >
            <div className="flex items-center min-w-0 flex-1">
                <div className="min-w-0 pr-4">
                    <div className="flex items-center gap-2">
                        <h3 className="text-xs sm:text-sm font-semibold text-foreground truncate">
                            {agent.name}
                        </h3>
                        {model && <span className="text-[12px] text-muted truncate">{model}</span>}
                    </div>
                    {agent.description && <p className="text-[12px] text-muted truncate mt-0.5">{agent.description}</p>}
                </div>
            </div>

            <div className="flex items-center gap-4 sm:gap-6">
                <div className="hidden md:flex items-center gap-4 text-[12px] tabular-nums text-muted">
                    <span>
                        {agent.messageCount.toLocaleString('en-US')}{' '}
                        {agent.messageCount === 1 ? 'question' : 'questions'}
                    </span>
                    {agent.answerRate !== null && (
                        <span className="text-foreground">
                            {agent.answerRate}% answered
                        </span>
                    )}
                </div>

                <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                    <button
                        onClick={() => onOpen(agent)}
                        className="px-3 py-1.5 rounded-lg border border-ghost hover:bg-surface-hover text-xs font-medium text-foreground transition-colors"
                    >
                        Manage
                    </button>
                </div>
            </div>
        </div>
    );
}
