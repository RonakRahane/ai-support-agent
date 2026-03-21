'use client';

import Sidebar from '../components/layout/Sidebar';

export default function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <div className="flex min-h-screen bg-stone-100">
            <Sidebar />
            <div style={{ marginLeft: 208 }} className="flex-1 flex flex-col min-w-0">
                {children}
            </div>
        </div>
    );
}
