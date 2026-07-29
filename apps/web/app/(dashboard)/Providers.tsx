'use client';

// Kept separate so the layout above stays a server component that can export metadata.

import type { ApiAgent } from '../lib/api';
import Sidebar from '../components/layout/Sidebar';
import TopBar from '../components/layout/TopBar';
import { SidebarProvider, useSidebar } from '../components/layout/SidebarContext';
import type { SidebarSize } from '../components/layout/sidebarSize';
import { AgentProvider } from '../components/layout/AgentContext';
import { PlatformNoticeBar } from '../components/layout/PlatformNoticeBar';
import { SessionGuard } from '../components/layout/SessionGuard';
import { LegalGate } from '../components/layout/LegalGate';

function DashboardContent({ children }: { children: React.ReactNode }) {
    const { width } = useSidebar();

    return (
        <div
            // A sidebar drag rewrites --sidebar-width here directly, outside React.
            data-sidebar-shell
            className="group/shell h-screen w-full flex overflow-hidden relative bg-page data-[resizing]:select-none"
            style={{ '--sidebar-width': `${width}px` } as React.CSSProperties}
        >
            <Sidebar />
            <div className="flex-1 flex flex-col min-w-0">
                <main
                    className="flex-1 flex flex-col min-w-0 overflow-y-auto hide-scrollbar relative bg-surface md:my-4 md:mr-4 md:ml-0 md:rounded-2xl md:border md:border-ghost md:shadow-sm"
                    // Card height below the context bar: 100dvh - 32px margins - 2px borders - 64px bar.
                    style={{ '--card-inner': 'calc(100dvh - 34px - 64px)' } as React.CSSProperties}
                >
                    <TopBar />
                    <PlatformNoticeBar />
                    <SessionGuard />
                    <LegalGate />
                    {/* Block flow on purpose: in a flex column an mx-auto wrapper with no width shrinks to its text. */}
                    <div className="flex-1 min-w-0">
                        {children}
                    </div>
                </main>
            </div>
        </div>
    );
}

export default function Providers({
    children,
    initialAgents,
    sidebar,
}: {
    children: React.ReactNode;
    initialAgents?: ApiAgent[] | null;
    sidebar?: SidebarSize;
}) {
    return (
        <SidebarProvider initialSize={sidebar}>
            <AgentProvider initialAgents={initialAgents}>
                <DashboardContent>{children}</DashboardContent>
            </AgentProvider>
        </SidebarProvider>
    );
}
