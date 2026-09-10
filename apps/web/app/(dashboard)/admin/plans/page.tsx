'use client';

import { CreditCard, Globe } from '../../../components/glyphs';
import { KnowledgePrices } from '../../../features/admin/KnowledgePrices';
import { PlanCatalogue } from '../../../features/admin/PlanCatalogue';
import { AdminSection } from '../AdminSection';

export default function AdminPlansPage() {
    return (
        <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-4 sm:space-y-6">
            <AdminSection
                icon={CreditCard}
                title="Plans & limits"
                what="What each tier and top-up pack allows and costs. Changes apply on the next request."
            >
                <PlanCatalogue />
            </AdminSection>
            <AdminSection
                icon={Globe}
                title="Knowledge prices"
                what="Credits a merchant spends to add knowledge: per web page crawled and per chunk indexed. Applies from the next source; message prices are set per model on Models & limits."
            >
                <KnowledgePrices />
            </AdminSection>
        </div>
    );
}
