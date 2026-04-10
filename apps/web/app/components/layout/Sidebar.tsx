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
                className="flex items-center w-full h-9 rounded-lg hover:bg-surface-hover transition-colors text-left overflow-hidden group"
            >
                <div className="w-9 h-full flex items-center justify-center shrink-0">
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
                </div>
                <div className="flex-1 flex items-center justify-between min-w-0 pr-3">
                    <span className="text-[13px] font-medium text-foreground truncate">{displayName}</span>
                    <ChevronUp
                        size={14}
                        className={`text-muted transition-transform duration-200 shrink-0 ${open ? 'rotate-0' : 'rotate-180'}`}
                    />
                </div>
            </button>

            {/* Dropdown Menu */}
            {open && (
                <div className="absolute bottom-full left-0 w-[200px] mb-2 bg-surface backdrop-blur-xl rounded-xl border border-ghost shadow-2xl overflow-hidden z-[100]">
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
    const { width, collapsed, mobileOpen, setMobileOpen } = useSidebar();

    return (
        <>
            {/* Mobile Overlay */}
            {mobileOpen && (
                <div 
                    className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[45] md:hidden transition-opacity duration-300"
                    onClick={() => setMobileOpen(false)}
                />
            )}
            <aside
                style={{ width: mobileOpen ? 260 : width }}
                className={`h-screen fixed top-0 left-0 bg-base backdrop-blur-xl border-r border-ghost flex flex-col z-50 transition-all duration-300 ease-in-out px-3 overflow-hidden ${
                    mobileOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'
                }`}
            >
                {/* Logo */}
                <div className="flex items-center w-full h-14 shrink-0 transition-opacity">
                    <div className="w-9 h-full flex items-center justify-center shrink-0">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className="text-foreground">
                            <path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>
                        </svg>
                    </div>
                </div>

                {/* Nav */}
                <nav className="flex-1 w-full mt-2 overflow-y-auto overflow-x-hidden pb-4">
                    {sections.map((section, idx) => (
                        <div key={section.label} className="w-full">
                            {idx > 0 && <div className="border-t border-ghost/60 my-2.5 mx-2" />}
                            
                            {/* Section label */}
                            <p className={`text-[9.5px] font-bold text-muted uppercase tracking-[0.08em] pl-3.5 mb-1.5 whitespace-nowrap transition-opacity duration-300 ${collapsed && !mobileOpen ? 'opacity-0' : 'opacity-100'}`}>
                                {section.label}
                            </p>
                            
                            <div className="w-full space-y-0.5">
                                {section.items.map((item) => {
                                    const active = pathname === item.href;
                                    return (
                                        <Link
                                            key={item.href}
                                            href={item.href}
                                            title={item.label}
                                            className={`flex items-center w-full h-9 rounded-lg overflow-hidden transition-colors ${
                                                active
                                                    ? 'bg-surface-hover/80 text-foreground font-medium'
                                                    : 'text-muted hover:text-foreground hover:bg-surface-hover/30'
                                            }`}
                                        >
                                            <div className="w-9 h-full flex items-center justify-center shrink-0">
                                                <item.icon size={16} strokeWidth={active ? 2 : 1.5} />
                                            </div>
                                            <span className={`text-[13px] whitespace-nowrap transition-opacity duration-300 ${collapsed && !mobileOpen ? 'opacity-0' : 'opacity-100'}`}>
                                                {item.label}
                                            </span>
                                        </Link>
                                    );
                                })}
                            </div>
                        </div>
                    ))}
                </nav>

                {/* Footer — Custom User Profile */}
                <div className="w-full shrink-0 mb-3 mt-4">
                    <UserProfileMenu />
                </div>
            </aside>
        </>
    );
}
