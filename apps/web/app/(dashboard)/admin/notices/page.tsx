'use client';

import { Megaphone } from '../../../components/glyphs';
import { NoticeComposer } from '../../../features/admin/NoticeComposer';
import { AdminSection } from '../AdminSection';

export default function AdminNoticesPage() {
    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <AdminSection
                icon={Megaphone}
                title="Notice to every merchant"
                what="A banner across the top of every merchant's dashboard until you retire it — for outages and maintenance."
            >
                <NoticeComposer />
            </AdminSection>
        </div>
    );
}
