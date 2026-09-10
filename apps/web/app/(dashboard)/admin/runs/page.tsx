'use client';

import { ListOrdered } from '../../../components/glyphs';
import { FleetRuns } from '../../../features/admin/FleetRuns';
import { AdminSection } from '../AdminSection';

export default function AdminRunsPage() {
    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <AdminSection
                icon={ListOrdered}
                title="Recent runs"
                what="The newest agent runs across every account: when, which agent, where it came from, how it ended, how long it took and what it cost. Messages are not shown."
            >
                <FleetRuns />
            </AdminSection>
        </div>
    );
}
