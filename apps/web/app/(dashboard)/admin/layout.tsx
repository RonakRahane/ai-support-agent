'use client';

import Link from 'next/link';
import { ShieldAlert } from '../../components/glyphs';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import { SectionHeader } from '../../components/layout/SectionTabs';
import { useViewer } from '../../features/admin/useViewer';

// This only hides the UI; every admin API route also checks the role on the server.
export default function AdminLayout({ children }: { children: React.ReactNode }) {
    const { isPlatformAdmin, loading, failure, reload } = useViewer();

    if (loading) return <Loading pad="py-24" />;

    if (failure) {
        return (
            <div className="px-4 md:px-8 pt-16 max-w-[560px] mx-auto">
                <ErrorState
                    variant="block"
                    icon={<ShieldAlert size={15} />}
                    message={`Could not check whether this account can open the platform console: ${failure}`}
                    detail="Nothing is shown until the check succeeds."
                    onRetry={reload}
                />
            </div>
        );
    }

    if (!isPlatformAdmin) {
        return (
            <div className="px-4 md:px-8 pt-16 max-w-[560px] mx-auto">
                <EmptyState
                    icon={<ShieldAlert size={18} />}
                    title="Not available on this account"
                    description="The platform console is only available to the team that runs this service."
                    action={<Link href="/" className="text-[13px] text-foreground underline underline-offset-4">Back to the dashboard</Link>}
                />
            </div>
        );
    }

    return (
        <>
            <div className="px-4 md:px-8 pt-6 max-w-[1400px] mx-auto">
                <SectionHeader
                    title="Platform"
                    description="Every account on this deployment."
                    tabs={[
                        { href: '/admin', label: 'Health', exact: true },
                        { href: '/admin/runs', label: 'Recent runs' },
                        { href: '/admin/logs', label: 'Server log' },
                        { href: '/admin/models', label: 'Models & limits' },
                        { href: '/admin/plans', label: 'Plans' },
                        { href: '/admin/notices', label: 'Notices' },
                    ]}
                />
            </div>
            {children}
        </>
    );
}
