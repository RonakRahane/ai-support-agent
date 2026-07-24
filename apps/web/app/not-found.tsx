import Link from 'next/link';
import { Button } from '@repo/ui/button';
import { EmptyState } from '@repo/ui/empty-state';

import { SearchX } from './components/glyphs';

export default function NotFound() {
    return (
        <main className="min-h-screen bg-base px-4 py-24">
            <div className="mx-auto max-w-[640px]">
                <EmptyState
                    icon={<SearchX size={18} />}
                    title="This page does not exist"
                    description="The link may be mistyped, or point to something that has since been moved or deleted."
                    action={<Link href="/agents"><Button variant="primary">Go to your agents</Button></Link>}
                />
            </div>
        </main>
    );
}
