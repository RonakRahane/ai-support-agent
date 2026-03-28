'use client';

import Sidebar from '../components/layout/Sidebar';
import { SidebarProvider, useSidebar } from '../components/layout/SidebarContext';

function DashboardContent({ children }: { children: React.ReactNode }) {
    const { width } = useSidebar();

    return (
        <div className="flex min-h-screen bg-base">
            <Sidebar />
            <div style={{ marginLeft: width }} className="flex-1 flex flex-col min-w-0 transition-[margin] duration-200 ease-in-out">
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
