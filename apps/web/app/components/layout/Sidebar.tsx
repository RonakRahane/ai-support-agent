'use client';

// Agent links are built from the address id, so a bad id gets the same links.

import { useEffect, useRef } from 'react';
import { usePathname } from 'next/navigation';
import Link from 'next/link';
import { useSidebar } from './SidebarContext';
import { useAgent } from './AgentContext';
import { CreditsCard } from './CreditsCard';
import { NAV_ICON, NAV_STROKE, NavItem, UserProfileMenu } from './SidebarNav';
import { accountNavFor, AGENT_NAV } from './navConfig';
import { useViewer } from '../../features/admin/useViewer';
import { navBadge } from '../../features/improvement/readyCount';
import { useReadyCount } from '../../features/improvement/useReadyCount';
import { useAlertsOn } from '../../features/alerts/alertStore';
import { useTicketAlerts } from '../../features/alerts/useTicketAlerts';
import type { NavCounts } from '../../lib/api';
import { agentIdFromPath, agentPath, agentSectionFromPath } from './agentRoute';
import { SidebarResize } from './SidebarResize';
import { IconButton } from '@repo/ui/icon-button';
import { BackIcon, CollapseIcon } from '../icons';
import { X } from '../glyphs';
import { Wordmark } from '../Wordmark';

const ASIDE_ID = 'dashboard-sidebar';

export default function Sidebar() {
    const pathname = usePathname() ?? '/';
    const { collapsed, toggleCollapsed, mobileOpen, setMobileOpen } = useSidebar();
    const { activeAgent } = useAgent();

    const routeAgentId = agentIdFromPath(pathname);
    const section = agentSectionFromPath(pathname);
    const shrunk = collapsed && !mobileOpen;
    const closeButton = useDrawer(pathname, mobileOpen, setMobileOpen);

    // Read once here, not per nav copy: the phone drawer renders the nav a second time.
    const alertsOn = useAlertsOn();
    const counts = useReadyCount(routeAgentId, { background: alertsOn });
    const agentName = activeAgent?.name ?? null;
    useTicketAlerts({ agentId: routeAgentId, agentName, counts, onActivity: section === 'activity', alertsOn });

    const body = (inDrawer: boolean) => (
        <aside
            id={inDrawer ? undefined : ASIDE_ID}
            // Width comes from --sidebar-width; the transition is off while a drag moves it.
            className={`relative flex flex-col h-full bg-transparent select-none shrink-0 ${inDrawer ? 'w-[min(288px,85vw)]' : 'w-[var(--sidebar-width)] transition-[width] duration-200 ease-out motion-reduce:transition-none group-data-[resizing]/shell:transition-none'}`}
        >
            {inDrawer
                ? <DrawerHeader buttonRef={closeButton} onClose={() => setMobileOpen(false)} />
                : <Header shrunk={shrunk} onToggle={toggleCollapsed} />}

            <nav className="flex-1 px-2 py-3 space-y-0.5 overflow-y-auto hide-scrollbar" aria-label="Primary">
                {routeAgentId ? (
                    <AgentNav
                        agentId={routeAgentId}
                        agentName={agentName}
                        section={section}
                        shrunk={shrunk}
                        counts={counts}
                    />
                ) : (
                    <AccountNav pathname={pathname} shrunk={shrunk} />
                )}
            </nav>

            {!shrunk && <div className="px-2"><CreditsCard /></div>}

            <div className="px-2 pb-4 pt-1">
                <UserProfileMenu collapsed={shrunk} />
            </div>

            {!inDrawer && <SidebarResize controls={ASIDE_ID} />}
        </aside>
    );

    return (
        <>
            <div className="hidden md:flex h-full">{body(false)}</div>
            {mobileOpen && (
                <div className="fixed inset-0 z-50 flex md:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
                    <div
                        className="bg-page shadow-xl h-full animate-drawer-in"
                        onClick={(e) => { if ((e.target as HTMLElement).closest('a')) setMobileOpen(false); }}
                    >
                        {body(true)}
                    </div>
                    <div className="flex-1 bg-black/40 animate-backdrop-in" onClick={() => setMobileOpen(false)} aria-hidden />
                </div>
            )}
        </>
    );
}

function useDrawer(pathname: string, open: boolean, setOpen: (open: boolean) => void) {
    const closeButton = useRef<HTMLButtonElement>(null);

    useEffect(() => { setOpen(false); }, [pathname, setOpen]);

    // Escape closes it; focus moves into it on open and back to what opened it on close.
    useEffect(() => {
        if (!open) return;
        const opener = document.activeElement as HTMLElement | null;
        closeButton.current?.focus();
        const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
        document.addEventListener('keydown', onKey);
        return () => {
            document.removeEventListener('keydown', onKey);
            opener?.focus?.();
        };
    }, [open, setOpen]);

    return closeButton;
}

function DrawerHeader({ buttonRef, onClose }: { buttonRef: React.RefObject<HTMLButtonElement | null>; onClose: () => void }) {
    return (
        <div className="flex items-center justify-between h-16 shrink-0 px-4 border-b border-ghost">
            <span className="text-[16px] font-semibold text-foreground">Menu</span>
            <button
                ref={buttonRef}
                type="button"
                onClick={onClose}
                className="inline-flex items-center justify-center w-10 h-10 -mr-2 rounded-lg text-muted hover:text-foreground hover:bg-surface-hover transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                aria-label="Close navigation"
            >
                <X size={20} />
            </button>
        </div>
    );
}

function Header({ shrunk, onToggle }: { shrunk: boolean; onToggle: () => void }) {
    return (
        <div className={`flex items-center h-20 pt-4 shrink-0 ${shrunk ? 'justify-center px-2' : 'justify-between px-3'}`}>
            {!shrunk && <Wordmark className="truncate pl-2.5 text-[16px] leading-none text-foreground/75" />}
            <IconButton
                label={shrunk ? 'Expand sidebar' : 'Collapse sidebar'}
                size="md"
                onClick={onToggle}
                aria-expanded={!shrunk}
                aria-controls={ASIDE_ID}
                aria-keyshortcuts="Meta+B Control+B"
                icon={(
                    <CollapseIcon
                        size={NAV_ICON}
                        strokeWidth={NAV_STROKE}
                        className={`transition-transform duration-200 ease-out motion-reduce:transition-none ${shrunk ? 'rotate-180' : ''}`}
                    />
                )}
            />
        </div>
    );
}

function AccountNav({ pathname, shrunk }: { pathname: string; shrunk: boolean }) {
    // Unknown is not an administrator: while loading or after a failure the admin entry is absent.
    const { viewer } = useViewer();
    const items = accountNavFor(viewer?.role);

    return (
        <div className="space-y-0.5">
            {items.map((item) => (
                <NavItem
                    key={item.href}
                    href={item.href}
                    icon={item.icon}
                    label={item.label}
                    active={item.href === '/' ? pathname === '/' : pathname.startsWith(item.href)}
                    collapsed={shrunk}
                />
            ))}
        </div>
    );
}

function AgentNav({
    agentId,
    agentName,
    section,
    shrunk,
    counts,
}: {
    agentId: string;
    agentName: string | null;
    section: string | null;
    shrunk: boolean;
    counts: NavCounts | null;
}) {
    return (
        <div className="space-y-0.5">
            <Link
                href="/agents"
                title="All agents"
                aria-label="All agents"
                className={`sidebar-item ${shrunk ? 'justify-center px-0' : ''}`}
            >
                <BackIcon size={NAV_ICON} strokeWidth={NAV_STROKE} className="shrink-0" />
                {!shrunk && <span className="truncate">All agents</span>}
            </Link>

            {!shrunk && (
                <p className="px-3 pt-4 pb-1.5 text-[11px] font-medium uppercase tracking-[0.06em] text-muted truncate">
                    {/* Never echo the raw id: an unresolved id must not look like a real agent. */}
                    {agentName ?? 'Agent'}
                </p>
            )}
            {shrunk && <div className="mx-auto my-2 h-px w-6 bg-ghost" aria-hidden />}

            {AGENT_NAV.map((item) => (
                <NavItem
                    key={item.section}
                    href={agentPath(agentId, item.section)}
                    icon={item.icon}
                    label={item.label}
                    active={section === item.section}
                    collapsed={shrunk}
                    {...navBadge(item.section, counts)}
                />
            ))}
        </div>
    );
}
