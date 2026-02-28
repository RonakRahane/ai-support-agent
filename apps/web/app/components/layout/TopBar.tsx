'use client';

interface TopBarProps {
    title: string;
    subtitle?: string;
    actions?: React.ReactNode;
}

export default function TopBar({ title, subtitle, actions }: TopBarProps) {
    return (
        <header className="flex items-center justify-between px-8 h-14 bg-white border-b border-stone-200 shrink-0">
            <div className="flex items-baseline gap-3">
                <h1 className="text-base font-semibold text-stone-900">{title}</h1>
                {subtitle && <span className="text-xs text-stone-400">{subtitle}</span>}
            </div>
            {actions && <div className="flex items-center gap-2">{actions}</div>}
        </header>
    );
}
