'use client';

import Sidebar from '../components/layout/Sidebar';
import { SidebarProvider, useSidebar } from '../components/layout/SidebarContext';

function DashboardContent({ children }: { children: React.ReactNode }) {
    const { width } = useSidebar();

    return (
        <div className="flex min-h-screen bg-base">
            <Sidebar />
            <div 
                className="flex-1 flex flex-col min-w-0 transition-all duration-300 ease-in-out md:ml-[var(--sidebar-width)] ml-0 w-full"
                style={{ '--sidebar-width': `${width}px` } as React.CSSProperties}
            >
                {children}
            </div>
        </div>
    );
}

export default function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <SidebarProvider>
            <DashboardContent>{children}</DashboardContent>
        </SidebarProvider>
    );
}
