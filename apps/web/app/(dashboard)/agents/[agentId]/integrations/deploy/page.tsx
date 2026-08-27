// Old address, kept as a redirect so existing links keep working.

import { redirect } from 'next/navigation';
import { agentPath } from '../../../../../components/layout/agentRoute';

export default async function MovedDeployRoute({ params }: { params: Promise<{ agentId: string }> }) {
    const { agentId } = await params;
    redirect(agentPath(agentId, 'settings', 'deploy'));
}
