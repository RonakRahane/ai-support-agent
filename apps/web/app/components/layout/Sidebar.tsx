'use client';

import { usePathname } from 'next/navigation';
import Link from 'next/link';
import { useUser, useClerk } from '@clerk/nextjs';
import { useState, useRef, useEffect } from 'react';
import { useSidebar } from './SidebarContext';
import {
    FileText,
    Type,
    Globe,
    HelpCircle,
    Settings,
    BarChart3,
    MessageSquare,
    AlertTriangle,
    Play,
    FlaskConical,
    Search,
    Activity,
    ScrollText,
    LogOut,
    ChevronUp,
} from 'lucide-react';

const sections = [
    {
        label: 'Data Sources',
        items: [
            { href: '/', icon: FileText, label: 'Files' },
            { href: '/text', icon: Type, label: 'Text' },
            { href: '/website', icon: Globe, label: 'Website' },
            { href: '/qa', icon: HelpCircle, label: 'Q&A' },
        ],
    },
    {
        label: 'Test & Preview',
        items: [
            { href: '/playground', icon: Play, label: 'Playground' },
            { href: '/chat-testing', icon: FlaskConical, label: 'Chat Testing' },
        ],
    },
    {
        label: 'Analytics',
        items: [
            { href: '/dashboard', icon: BarChart3, label: 'Dashboard' },
            { href: '/usage', icon: Activity, label: 'Usage' },
            { href: '/chat-logs', icon: ScrollText, label: 'Chat Logs' },
            { href: '/knowledge-gaps', icon: Search, label: 'Knowledge Gaps' },
        ],
    },
    {
        label: 'Manage',
        items: [
            { href: '/escalations', icon: AlertTriangle, label: 'Escalations' },
            { href: '/settings', icon: Settings, label: 'Settings' },
        ],
    },
];

function UserProfileMenu() {
    const { user } = useUser();
    const { signOut } = useClerk();
    const [open, setOpen] = useState(false);
    const menuRef = useRef<HTMLDivElement>(null);

    // Close menu when clicking outside
    useEffect(() => {
        const handleClickOutside = (e: MouseEvent) => {
            if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
                setOpen(false);
            }
        };
        if (open) document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, [open]);

    if (!user) return null;

    const displayName = user.firstName
        ? `${user.firstName}${user.lastName ? ` ${user.lastName}` : ''}`
        : user.username || 'User';
    const displayEmail = user.primaryEmailAddress?.emailAddress || '';
    const avatarUrl = user.imageUrl;

    return (
        <div ref={menuRef} className="relative w-full">
            {/* Trigger Button */}
            <button
                onClick={() => setOpen((v) => !v)}
                className="flex items-center gap-2.5 w-full px-2.5 py-2 rounded-sm hover:bg-surface-hover transition-colors text-left group justify-between"
            >
                <div className="flex items-center gap-2.5 min-w-0">
                    {avatarUrl ? (
                        <img
                            src={avatarUrl}
                            alt={displayName}
                            className="w-6 h-6 rounded-full object-cover border border-ghost"
                        />
                    ) : (
                        <div className="w-6 h-6 rounded-full bg-surface-hover border border-ghost flex items-center justify-center text-[10px] font-medium text-foreground">
                            {displayName.charAt(0).toUpperCase()}
                        </div>
                    )}
                    <span className="text-[13px] font-medium text-foreground truncate">{displayName}</span>
                </div>
                <ChevronUp
                    size={14}
                    className={`text-muted transition-transform duration-200 shrink-0 ${open ? 'rotate-0' : 'rotate-180'}`}
                />
            </button>

            {/* Dropdown Menu */}
            {open && (
                <div className="absolute bottom-full left-0 right-0 mb-1 bg-surface/90 backdrop-blur-xl rounded-sm border border-ghost shadow-2xl overflow-hidden z-[100]">
                    {/* User Info Header */}
                    <div className="px-3 py-3 border-b border-ghost">
                        <div className="flex items-center gap-2.5">
                            {avatarUrl ? (
                                <img src={avatarUrl} alt={displayName} className="w-8 h-8 rounded-full object-cover ring-1 ring-ghost" />
                            ) : (
                                <div className="w-8 h-8 rounded-full bg-surface-hover flex items-center justify-center text-sm font-medium text-foreground">
                                    {displayName.charAt(0).toUpperCase()}
                                </div>
                            )}
                            <div className="min-w-0">
                                <p className="text-[12.5px] font-medium text-foreground truncate">{displayName}</p>
                                <p className="text-[11px] text-muted truncate">{displayEmail}</p>
                            </div>
                        </div>
                    </div>

                    {/* Actions */}
                    <div className="py-1">
                        <button
                            onClick={() => { setOpen(false); signOut({ redirectUrl: '/landing' }); }}
                            className="flex items-center gap-2 w-full px-3 py-2 text-[12px] text-red-500 hover:bg-red-500/10 transition-colors"
                        >
                            <LogOut size={14} />
                            Sign out
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}

export default function Sidebar() {
    const pathname = usePathname();
    const { width, collapsed } = useSidebar();

    return (
        <aside
            style={{ width }}
            className="h-screen fixed top-0 left-0 bg-base border-r border-ghost flex flex-col z-50 transition-[width] duration-200 ease-in-out overflow-hidden"
        >
            {/* Logo */}
            <div className={`flex items-center h-14 border-b border-transparent shrink-0 ${collapsed ? 'justify-center px-0' : 'gap-3 px-6'}`}>
                <div className="w-5 h-5 flex items-center justify-center shrink-0 text-foreground">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>
                    </svg>
                </div>
            </div>

            {/* Nav */}
            <nav className="flex-1 py-2 overflow-y-auto overflow-x-hidden px-2 transition-[padding] duration-200">
                {sections.map((section, idx) => (
                    <div key={section.label} className="mb-2">
                        {/* Section label — fades out when collapsed */}
                        <div className={`overflow-hidden transition-all duration-200 ease-in-out ${collapsed ? 'max-h-0 opacity-0 mb-0' : 'max-h-8 opacity-100 mb-1'}`}>
                            <p className="text-[9.5px] font-bold text-muted uppercase tracking-[0.08em] px-2.5 mt-1 whitespace-nowrap">
                                {section.label}
                            </p>
                        </div>
                        {/* Divider — fades in when collapsed */}
                        {idx > 0 && (
                            <div className={`border-t border-ghost mx-auto transition-all duration-200 ${collapsed ? 'w-6 opacity-100 my-1.5' : 'w-0 opacity-0 my-0'}`} />
                        )}
                        {section.items.map((item) => {
                            const active = pathname === item.href;
                            return (
                                <Link
                                    key={item.href}
                                    href={item.href}
                                    title={item.label}
                                    className={`flex items-center gap-2.5 rounded-sm mb-0.5 transition-all duration-200 whitespace-nowrap ${
                                        collapsed ? 'justify-center px-2 py-2' : 'px-3 py-[7px] text-[13px]'
                                    } ${active
                                        ? 'bg-surface-hover text-foreground font-medium'
                                        : 'text-muted hover:text-foreground hover:bg-surface-hover/30'
                                    }`}
                                >
                                    <item.icon size={16} strokeWidth={active ? 2 : 1.5} className={`shrink-0 transition-colors ${active ? 'text-foreground' : 'text-muted'}`} />
                                    <span className={`transition-all duration-200 ease-in-out overflow-hidden ${collapsed ? 'w-0 opacity-0' : 'w-auto opacity-100'}`}>
                                        {item.label}
                                    </span>
                                </Link>
                            );
                        })}
                    </div>
                ))}
            </nav>

            {/* Footer — Custom User Profile */}
            <div className={`mt-auto ${collapsed ? 'p-1.5' : 'p-3'}`}>
                {collapsed ? <CollapsedUserProfile /> : <UserProfileMenu />}
            </div>
        </aside>
    );
}

function CollapsedUserProfile() {
    const { user } = useUser();
    if (!user) return null;

    const displayName = user.firstName
        ? `${user.firstName}${user.lastName ? ` ${user.lastName}` : ''}`
        : user.username || 'User';
    const avatarUrl = user.imageUrl;

    return (
        <div className="flex justify-center">
            {avatarUrl ? (
                <img
                    src={avatarUrl}
                    alt={displayName}
                    title={displayName}
                    className="w-7 h-7 rounded-full object-cover border border-ghost"
                />
            ) : (
                <div
                    title={displayName}
                    className="w-7 h-7 rounded-full bg-surface-hover border border-ghost flex items-center justify-center text-[10px] font-medium text-foreground"
                >
                    {displayName.charAt(0).toUpperCase()}
                </div>
            )}
        </div>
    );
}
