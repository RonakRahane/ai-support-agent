'use client';

import { Cpu, Gauge } from '../../../components/glyphs';
import { ModelRegistry } from '../../../features/admin/ModelRegistry';
import { RateLimitCeilings } from '../../../features/admin/RateLimitCeilings';
import { AdminSection } from '../AdminSection';

export default function AdminModelsPage() {
    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <AdminSection
                icon={Cpu}
                title="Model registry"
                what="Which models exist on this deployment, which is the default, what each costs per token, and the credits a message on it takes."
            >
                <ModelRegistry />
            </AdminSection>
            <AdminSection
                icon={Gauge}
                title="Rate limits"
                what="The request limits in force for each entry point."
            >
                <RateLimitCeilings />
            </AdminSection>
        </div>
    );
}
