// The id is not checked here; the agent layout refuses ids the caller does not own.

import { redirect } from 'next/navigation';
import { AGENT_HOME, agentPath } from '../../../components/layout/agentRoute';

export default async function AgentIndex({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = await params;
    redirect(agentPath(agentId, AGENT_HOME));
}
