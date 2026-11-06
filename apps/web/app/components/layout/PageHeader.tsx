import type { ReactNode } from 'react';

export function PageTitle({ children }: { children: ReactNode }) {
    return (
        <h1 className="text-[18px] sm:text-[20px] md:text-[26px] font-semibold text-foreground tracking-[-0.02em] leading-tight">
            {children}
        </h1>
    );
}

export function PageDescription({ children }: { children: ReactNode }) {
    return <p className="text-[12px] sm:text-[13px] md:text-[14px] text-muted mt-1.5 leading-relaxed">{children}</p>;
}

export interface PageHeaderProps {
    title: ReactNode;
    description?: ReactNode;
    children?: ReactNode;
    divider?: boolean;
}

export function PageHeader({ title, description, children, divider = true }: PageHeaderProps) {
    return (
        <header
            className={`flex flex-wrap items-end justify-between gap-4 ${
                divider ? 'border-b border-ghost pb-5' : ''
            }`}
        >
            <div className="min-w-0">
                <PageTitle>{title}</PageTitle>
                {description && <PageDescription>{description}</PageDescription>}
            </div>
            {children}
        </header>
    );
}
