'use client';

// An anchor, not a button, so middle-click and open-in-new-tab work.

import type { ReactNode } from 'react';
import Link from 'next/link';
import { ArrowUpRight } from '../../components/glyphs';

export function StepLink({ href, children }: { href: string; children: ReactNode }) {
    return (
        <Link
            href={href}
            className="inline-flex items-center gap-1.5 rounded-xl border border-ghost px-3 py-2 text-xs font-medium text-foreground transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-foreground/30"
        >
            {children}
            <ArrowUpRight size={12} strokeWidth={2} aria-hidden="true" />
        </Link>
    );
}
