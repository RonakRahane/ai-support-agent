'use client';

import { Activity, AlertTriangle } from '../../components/glyphs';
import { PlatformHealth } from '../../features/admin/PlatformHealth';
import { RecentFailures } from '../../features/admin/RecentFailures';
import { AdminSection } from './AdminSection';

export default function AdminHealthPage() {
    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <AdminSection
                icon={Activity}
                title="Health and throughput"
                what="Run outcomes across every account, the background worker, provider circuit breakers, and tool and retrieval health."
            >
                <PlatformHealth />
            </AdminSection>
            <AdminSection
                icon={AlertTriangle}
                title="Recent failures"
                what="Background jobs that failed their last try or ran out of time, and active agents on a model outside the enabled registry."
            >
                <RecentFailures />
            </AdminSection>
        </div>
    );
}
