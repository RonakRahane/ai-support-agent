'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useUser, useClerk } from '@clerk/nextjs';
import { ChevronUpIcon, type IconComponent, SettingsIcon, SignOutIcon } from '../icons';
import { MenuItem, MenuPanel, useMenu } from '@repo/ui/menu';

const SIGNED_OUT_URL = process.env.NEXT_PUBLIC_LANDING_URL || '/sign-in';

export const NAV_ICON = 18;
export const NAV_STROKE = 1.5;

export function NavItem({
    href,
    icon: Icon,
    label,
    active,
    collapsed,
    count,
    countLabel,
    urgent = false,
}: {
    href: string;
    icon: IconComponent;
    label: string;
    active: boolean;
    collapsed: boolean;
    count?: number | null;
    countLabel?: string;
    urgent?: boolean;
}) {
    const waiting = typeof count === 'number' && count > 0;
    const described = waiting ? `${label}, ${countLabel ?? count}` : label;
    const dot = urgent ? 'bg-danger' : 'bg-foreground/70';
    return (
        <Link
            href={href}
            title={described}
            aria-current={active ? 'page' : undefined}
            aria-label={collapsed ? described : undefined}
            className={`sidebar-item relative ${active ? 'sidebar-item-active' : ''} ${collapsed ? 'justify-center px-0' : ''} ${waiting && !collapsed ? 'pr-2' : ''} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60`}
        >
            <Icon size={NAV_ICON} strokeWidth={NAV_STROKE} className="shrink-0" />
            {!collapsed && (
                <span className="flex min-w-0 flex-1 items-center gap-1.5">
                    <span className="truncate">{label}</span>
                    {waiting && (
                        <span className="ml-auto shrink-0 text-[11px] font-semibold tabular-nums text-foreground">
                            {urgent && <span aria-hidden className={`mr-1.5 inline-block size-1.5 rounded-full align-middle ${dot}`} />}
                            <span aria-hidden>{count}</span>
                            <span className="sr-only">{countLabel ?? count}</span>
                        </span>
                    )}
                </span>
            )}
            {waiting && collapsed && <span aria-hidden className={`absolute right-3 top-1.5 h-1.5 w-1.5 rounded-full ${dot}`} />}
        </Link>
    );
}

export function UserProfileMenu({ collapsed = false }: { collapsed?: boolean }) {
    const { user } = useUser();
    const { signOut } = useClerk();
    const router = useRouter();
    const menu = useMenu('account');

    if (!user) return null;

    const displayName = user.firstName
        ? `${user.firstName}${user.lastName ? ` ${user.lastName}` : ''}`
        : user.username || 'User';
    const displayEmail = user.primaryEmailAddress?.emailAddress || '';

    return (
        <div ref={menu.containerRef} className="relative w-full">
            <button
                type="button"
                {...menu.triggerProps}
                title={displayName}
                aria-label={collapsed ? `Account: ${displayName}` : undefined}
                className={`sidebar-item ${collapsed ? 'justify-center px-0' : ''} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60`}
            >
                <span className="w-6 h-6 rounded-full bg-surface-hover border flex items-center justify-center text-[11px] font-semibold text-foreground shrink-0">
                    {displayName.charAt(0).toUpperCase()}
                </span>
                {!collapsed && (
                    <span className="flex-1 flex items-center justify-between min-w-0">
                        <span className="text-foreground truncate">{displayName}</span>
                        <ChevronUpIcon
                            size={14}
                            className={`transition-transform duration-200 shrink-0 ${menu.open ? 'rotate-0' : 'rotate-180'}`}
                        />
                    </span>
                )}
            </button>

            {menu.open && (
                <MenuPanel {...menu.panelProps} placement="top" label="Account">
                    <div className="border-b px-3 py-3">
                        <p className="text-[13px] font-medium text-foreground truncate">{displayName}</p>
                        <p className="text-[11px] text-muted truncate">{displayEmail}</p>
                    </div>
                    <MenuItem
                        icon={<SettingsIcon size={14} />}
                        onClick={() => { menu.close(); router.push('/settings#security'); }}
                    >
                        Account &amp; password
                    </MenuItem>
                    <MenuItem
                        icon={<SignOutIcon size={14} />}
                        tone="danger"
                        onClick={() => { menu.close(); signOut({ redirectUrl: SIGNED_OUT_URL }); }}
                    >
                        Sign out
                    </MenuItem>
                </MenuPanel>
            )}
        </div>
    );
}
