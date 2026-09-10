'use client';

import { Card } from '@repo/ui/card';
import type { Cpu } from '../../components/glyphs';

export function AdminSection({ icon: Icon, title, what, children }: {
    icon: typeof Cpu; title: string; what: string; children: React.ReactNode;
}) {
    return (
        <Card as="section" className="space-y-4">
            <div>
                <div className="flex items-center gap-2 text-muted">
                    <Icon size={13} strokeWidth={1.5} />
                    <h2 className="text-xs font-medium tracking-tight uppercase">{title}</h2>
                </div>
                <p className="mt-1.5 text-[11px] leading-relaxed text-muted">{what}</p>
            </div>
            {children}
        </Card>
    );
}
