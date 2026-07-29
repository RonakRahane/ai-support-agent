'use client';

import React from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { ThemeToggle } from "./ThemeToggle";
import { useSidebar } from "./SidebarContext";
import { useAgent } from "./AgentContext";
import { agentIdFromPath, agentPath, agentSectionFromPath, AGENT_HOME } from "./agentRoute";
import { AgentsIcon, CheckIcon, ChevronDownIcon, MenuIcon, PlusIcon } from '../icons';
import { MenuItem, MenuPanel, MenuSection, useMenu } from '@repo/ui/menu';
import Link from 'next/link';
import { ACCOUNT_NAV, AGENT_NAV } from './navConfig';
import { useViewer } from '../../features/admin/useViewer';
import { workspaceLabel } from '../../features/account/workspace';
import { useApiOnline } from './useApiOnline';
import { useAgentList, type AgentListStatus } from '../../features/agents/useAgentList';

interface TopBarProps {
    actions?: React.ReactNode;
}

export default function TopBar({ actions }: TopBarProps) {
    const { setMobileOpen } = useSidebar();
    const { agents, activeAgent } = useAgent();
    const agentList = useAgentList();
    const { viewer } = useViewer();
    const router = useRouter();
    const pathname = usePathname() ?? '/';

    const routeAgentId = agentIdFromPath(pathname);
    const section = agentSectionFromPath(pathname) ?? AGENT_HOME;
    const sectionLabel = AGENT_NAV.find((item) => item.section === section)?.label ?? null;
    const accountLabel = ACCOUNT_NAV.find((item) => item.href === '/' ? pathname === '/' : pathname.startsWith(item.href))?.label
        ?? (pathname.startsWith('/admin') ? 'Platform' : null);

    const agentMenu = useMenu('agent-switcher');

    const switchTo = (agentId: string) => {
        agentMenu.close();
        router.push(agentPath(agentId, section));
    };

    return (
        <header className="sticky top-0 z-40 flex h-16 shrink-0 items-center justify-between gap-2 border-b px-3 sm:px-5 md:px-8 bg-surface/95 backdrop-blur-sm select-none">
            <div className="flex items-center gap-1.5 sm:gap-2.5 flex-1 min-w-0">
                <button
                    type="button"
                    onClick={() => setMobileOpen(true)}
                    className="flex md:hidden items-center justify-center w-10 h-10 rounded-lg text-muted hover:text-foreground hover:bg-surface-hover transition-colors shrink-0"
                    aria-label="Open navigation"
                >
                    <MenuIcon size={18} />
                </button>

                <nav className="flex items-center gap-2.5 text-[14px] min-w-0 overflow-hidden" aria-label="Breadcrumb">
                    <Crumb href="/" label={workspaceLabel(viewer)} hideLabelOnMobile />

                    {routeAgentId ? (
                        <>
                            <Separator hideOnMobile />
                            <Crumb href="/agents" label="Agents" hideLabelOnMobile />
                            <Separator hideOnMobile />
                            <div ref={agentMenu.containerRef} className="relative min-w-0">
                                <button
                                    type="button"
                                    {...agentMenu.triggerProps}
                                    className="flex items-center gap-1 px-1.5 py-1 -mx-1.5 rounded-md hover:bg-surface-hover transition-colors text-foreground/75 hover:text-foreground min-w-0 max-w-[180px] sm:max-w-[260px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                                    title="Switch agent, staying on this page"
                                >
                                    <span className="truncate">{activeAgent?.name ?? 'Agent'}</span>
                                    <ChevronDownIcon size={14} className="text-muted shrink-0" />
                                </button>
                                {agentMenu.open && (
                                    <AgentMenu
                                        panelId={agentMenu.panelProps.id}
                                        agents={agents}
                                        status={agentList}
                                        currentId={routeAgentId}
                                        onPick={switchTo}
                                        onManage={() => { agentMenu.close(); router.push('/agents'); }}
                                    />
                                )}
                            </div>
                            {sectionLabel && (
                                <>
                                    <Separator />
                                    <span className="font-semibold text-foreground truncate" aria-current="page">{sectionLabel}</span>
                                </>
                            )}
                        </>
                    ) : accountLabel ? (
                        <>
                            <Separator hideOnMobile />
                            <span className="font-semibold text-foreground truncate" aria-current="page">{accountLabel}</span>
                        </>
                    ) : null}

                    <LiveDot />
                </nav>
            </div>

            <div className="flex items-center gap-2">
                {actions && <div className="flex items-center gap-2">{actions}</div>}
                <ThemeToggle />
            </div>
        </header>
    );
}

function Separator({ hideOnMobile = false }: { hideOnMobile?: boolean }) {
    return <span className={`text-muted/50 shrink-0 select-none ${hideOnMobile ? 'hidden sm:inline' : ''}`} aria-hidden>›</span>;
}

function Crumb({ href, label, hideLabelOnMobile = false }: {
    href: string; label: string;
    hideLabelOnMobile?: boolean;
}) {
    return (
        <Link
            href={href}
            aria-label={label}
            className={`px-1.5 py-1 -mx-1.5 rounded-md text-muted hover:text-foreground hover:bg-surface-hover transition-colors shrink-0 truncate max-w-[200px] ${hideLabelOnMobile ? 'hidden sm:inline-block' : ''}`}
        >
            {label}
        </Link>
    );
}

function LiveDot() {
    const online = useApiOnline();
    if (online === null) return null;
    return (
        <span className="ml-3 hidden sm:flex items-center gap-2 text-[13px] text-muted shrink-0" title={online ? 'The service is answering.' : 'The service is not answering.'}>
            <span className={`inline-block h-[7px] w-[7px] rounded-full ${online ? 'bg-success' : 'bg-danger'}`} aria-hidden />
            {online ? 'Online' : 'Offline'}
        </span>
    );
}

function AgentMenu({
    panelId,
    agents,
    currentId,
    onPick,
    onManage,
    status,
}: {
    panelId: string;
    agents: { id: string; name: string }[];
    status: AgentListStatus;
    currentId: string;
    onPick: (id: string) => void;
    onManage: () => void;
}) {
    return (
        <MenuPanel
            id={panelId}
            width="lg"
            label="Agents"
            className="py-0"
        >
            <MenuSection title="Agents" trailing={
                <span className="text-[10px] font-normal normal-case tracking-normal text-muted">
                    {status.total !== null ? `${status.total} available` : status.state === 'stale' ? 'saved copy' : status.state === 'loading' ? 'loading…' : 'unavailable'}
                </span>
            } />
            {status.state === 'failed' && (
                <div className="px-3 py-2 text-[12px] text-danger">
                    Your agents could not be loaded{status.error ? `: ${status.error}` : '.'}{' '}
                    <button type="button" onClick={status.retry} disabled={status.retrying} className="font-medium underline underline-offset-2 disabled:opacity-60">
                        {status.retrying ? 'Trying…' : 'Try again'}
                    </button>
                </div>
            )}

            <div className="hide-scrollbar max-h-56 overflow-y-auto py-1">
                {agents.map((ag) => (
                    <MenuItem
                        key={ag.id}
                        icon={<AgentsIcon size={15} className="text-muted shrink-0" />}
                        selected={currentId === ag.id}
                        trailing={currentId === ag.id ? <CheckIcon size={14} className="text-success shrink-0" /> : undefined}
                        onClick={() => onPick(ag.id)}
                    >
                        {ag.name}
                    </MenuItem>
                ))}
            </div>

            <div className="border-t border-ghost/60 py-1">
                <MenuItem icon={<PlusIcon size={14} />} onClick={onManage}>
                    Create / manage agents
                </MenuItem>
            </div>
        </MenuPanel>
    );
}
