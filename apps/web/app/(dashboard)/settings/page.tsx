'use client';

import { Card } from '@repo/ui/card';
import { useUser } from '@clerk/nextjs';
import { useAgent } from '../../components/layout/AgentContext';
import { useAgentList } from '../../features/agents/useAgentList';
import { useViewer } from '../../features/admin/useViewer';
import { roleLabel } from '../../lib/roles';
import { DangerZone } from './DangerZone';
import { WorkspaceIdentity } from './WorkspaceIdentity';
import { PasswordSection } from './PasswordSection';
import { TicketAlerts } from './TicketAlerts';
import { PageHeader } from '../../components/layout/PageHeader';

export default function SettingsPage() {
    const { user } = useUser();
    const { agents } = useAgent();
    const list = useAgentList();
    const { viewer, loading: viewerLoading } = useViewer();

    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[900px] mx-auto space-y-4 sm:space-y-6">
            <PageHeader
                title="Workspace settings"
                description={<>Settings that apply to the whole account. An individual agent&apos;s name, prompt and behaviour are on that agent.</>}
            />

            <Section title="Workspace">
                <WorkspaceIdentity />
            </Section>

            <Section title="Account">
                <Field label="Signed in as" value={user?.primaryEmailAddress?.emailAddress ?? '—'} />
                <Field label="Your name" value={user?.fullName ?? '—'} />
                <Field label="Role" value={viewer ? roleLabel(viewer.role) : viewerLoading ? '…' : '—'} />
                <Field label="Agents" value={list.total !== null ? String(list.total) : list.state === 'loading' ? '…' : 'Not known — the agent list did not load'} />
                <p className="text-[11px] text-muted leading-relaxed pt-1">
                    Your name and email come from your sign-in. Change your password under Security, below.
                </p>
            </Section>

            <div id="alerts">
                <Section title="Alerts">
                    <TicketAlerts />
                </Section>
            </div>

            <div id="security">
                <Section title="Security">
                    <PasswordSection />
                </Section>
            </div>

            <DangerZone agents={agents} list={list} />
        </div>
    );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
    return (
        <Card as="section" className="space-y-3">
            <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-foreground">{title}</h2>
            {children}
        </Card>
    );
}

function Field({ label, value }: { label: string; value: string }) {
    return (
        <div className="flex items-baseline justify-between gap-4 text-[13px] border-t border-ghost pt-3">
            <span className="text-muted">{label}</span>
            <span className="text-foreground font-medium truncate">{value}</span>
        </div>
    );
}
