export function filterAgents<T extends { name: string; description?: string | null }>(
    agents: readonly T[],
    query: string,
): T[] {
    const needle = query.toLowerCase();
    return agents.filter(
        (agent) =>
            agent.name.toLowerCase().includes(needle) ||
            Boolean(agent.description && agent.description.toLowerCase().includes(needle)),
    );
}

// Leave model out when none is chosen, so the server picks its default.
export function createAgentBody(data: { name: string; description?: string; model?: string }): {
    name: string; description: string; model?: string;
} {
    return {
        name: data.name,
        // Keep an empty description empty; filler would look as if the merchant wrote it.
        description: data.description?.trim() ?? '',
        ...(data.model ? { model: data.model } : {}),
    };
}
