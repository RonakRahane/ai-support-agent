'use client';

import { ScrollText } from '../../../components/glyphs';
import { ServerLog } from '../../../features/admin/ServerLog';
import { AdminSection } from '../AdminSection';

export default function AdminLogsPage() {
    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <AdminSection
                icon={ScrollText}
                title="Server log"
                what="The newest log lines from this server process. Warnings and errors by default; switch to Everything for all lines."
            >
                <ServerLog />
            </AdminSection>
        </div>
    );
}
