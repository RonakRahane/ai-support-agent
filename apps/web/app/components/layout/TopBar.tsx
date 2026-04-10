'use client';

import { ThemeToggle } from "./ThemeToggle";
import { useSidebar } from "./SidebarContext";
import { PanelLeft, Menu } from "lucide-react";

interface TopBarProps {
    title: string;
    subtitle?: string;
    actions?: React.ReactNode;
}

export default function TopBar({ title, subtitle, actions }: TopBarProps) {
    const { toggleCollapsed, collapsed, setMobileOpen } = useSidebar();

    return (
        <header className="flex items-center justify-between px-4 md:px-6 h-14 bg-surface/70 backdrop-blur-xl border-b border-ghost shrink-0 sticky top-0 z-40 transition-colors duration-300">
            <div className="flex items-center gap-3 flex-1">
                {/* Mobile Menu Toggle */}
                <button
                    onClick={() => setMobileOpen(true)}
                    className="flex md:hidden items-center justify-center w-8 h-8 rounded-xl text-muted hover:text-foreground hover:bg-surface-hover transition-colors"
                >
                    <Menu size={18} strokeWidth={1.5} />
                </button>

                {/* Desktop Sidebar Toggle */}
                <button
                    onClick={toggleCollapsed}
                    className="hidden md:flex items-center justify-center w-8 h-8 rounded-xl text-muted hover:text-foreground hover:bg-surface-hover transition-colors"
                    title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                >
                    <PanelLeft size={18} strokeWidth={1.5} />
                </button>

                {title ? (
                    <div className="flex items-baseline gap-3">
                        <h1 className="text-sm font-medium tracking-tight text-foreground">{title}</h1>
                        {subtitle && <span className="text-[13px] text-muted">{subtitle}</span>}
                    </div>
                ) : (
                    <div className="flex items-center gap-2 text-muted px-2 py-1.5 w-64">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
                        <span className="text-xs">Find anything...</span>
                    </div>
                )}
            </div>
            <div className="flex items-center gap-3">
                {actions && <div className="flex items-center gap-2">{actions}</div>}
                <ThemeToggle />
            </div>
        </header>
    );
}
