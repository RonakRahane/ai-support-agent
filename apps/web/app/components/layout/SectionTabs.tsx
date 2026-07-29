'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { PageDescription, PageTitle } from './PageHeader';

export interface SectionTab {
    href: string;
    label: string;
    exact?: boolean;
    active?: boolean;
}

export function SectionTabs({ tabs, shallow = false, flush = false, label = 'Section' }: {
    tabs?: SectionTab[];
    // Shallow: replaceState changes the URL without a server round trip; Next keeps useSearchParams in step.
    shallow?: boolean;
    flush?: boolean;
    label?: string;
}) {
    const pathname = usePathname() ?? '';

    if (!tabs || tabs.length === 0) return null;

    return (
        <nav className={`flex flex-wrap items-center gap-1 ${flush ? '' : 'border-b border-ghost'}`} aria-label={label}>
            {tabs.map((tab) => {
                const active = tab.active ?? (tab.exact ? pathname === tab.href : pathname.startsWith(tab.href));
                return (
                    <Link
                        key={tab.href}
                        href={tab.href}
                        aria-current={active ? 'page' : undefined}
                        onClick={shallow ? (event) => {
                            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
                            event.preventDefault();
                            window.history.replaceState(null, '', tab.href);
                        } : undefined}
                        className={`-mb-px border-b px-3 py-2.5 text-[13px] transition-colors duration-150 ${
                            active
                                ? 'border-foreground font-medium text-foreground'
                                : 'border-transparent text-muted hover:text-foreground'
                        }`}
                    >
                        {tab.label}
                    </Link>
                );
            })}
        </nav>
    );
}

export function SectionHeader({
    title,
    description,
    tabs,
    children,
}: {
    title: string;
    description: string;
    tabs?: SectionTab[];
    children?: React.ReactNode;
}) {
    return (
        <div className="space-y-5 pt-2">
            <div className="flex flex-wrap items-end justify-between gap-4">
                <div className="min-w-0">
                    <PageTitle>{title}</PageTitle>
                    <PageDescription>{description}</PageDescription>
                </div>
                {children}
            </div>
            <SectionTabs tabs={tabs} />
        </div>
    );
}
