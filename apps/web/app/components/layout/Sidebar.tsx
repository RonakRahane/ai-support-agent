'use client';

import { usePathname } from 'next/navigation';
import Link from 'next/link';
import { useUser, useClerk } from '@clerk/nextjs';
import { useState, useRef, useEffect } from 'react';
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
        <div ref={menuRef} className="relative">
            {/* Trigger Button */}
            <button
                onClick={() => setOpen((v) => !v)}
                className="flex items-center gap-2.5 w-full px-2 py-2 rounded-lg hover:bg-stone-50 transition-colors text-left group"
            >
                {avatarUrl ? (
                    <img
                        src={avatarUrl}
                        alt={displayName}
                        className="w-7 h-7 rounded-full object-cover ring-1 ring-stone-200"
                    />
                ) : (
                    <div className="w-7 h-7 rounded-full bg-stone-200 flex items-center justify-center text-xs font-bold text-stone-600">
                        {displayName.charAt(0).toUpperCase()}
                    </div>
                )}
                <div className="flex-1 min-w-0">
                    <p className="text-[12px] font-medium text-stone-800 truncate">{displayName}</p>
                </div>
                <ChevronUp
                    size={14}
                    className={`text-stone-400 transition-transform duration-200 ${open ? 'rotate-0' : 'rotate-180'}`}
                />
            </button>

            {/* Dropdown Menu */}
            {open && (
                <div className="absolute bottom-full left-0 right-0 mb-1 bg-white rounded-xl border border-stone-200 shadow-lg overflow-hidden z-[100]">
                    {/* User Info Header */}
                    <div className="px-3 py-3 border-b border-stone-100">
                        <div className="flex items-center gap-2.5">
                            {avatarUrl ? (
                                <img src={avatarUrl} alt={displayName} className="w-8 h-8 rounded-full object-cover ring-1 ring-stone-200" />
                            ) : (
                                <div className="w-8 h-8 rounded-full bg-stone-200 flex items-center justify-center text-sm font-bold text-stone-600">
                                    {displayName.charAt(0).toUpperCase()}
                                </div>
                            )}
                            <div className="min-w-0">
                                <p className="text-[12.5px] font-semibold text-stone-900 truncate">{displayName}</p>
                                <p className="text-[11px] text-stone-400 truncate">{displayEmail}</p>
                            </div>
                        </div>
                    </div>

                    {/* Actions */}
                    <div className="py-1">
                        <button
                            onClick={() => { setOpen(false); signOut({ redirectUrl: '/landing' }); }}
                            className="flex items-center gap-2 w-full px-3 py-2 text-[12px] text-red-600 hover:bg-red-50 transition-colors"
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

    return (
        <aside
            style={{ width: 208, minWidth: 208 }}
            className="h-screen fixed top-0 left-0 bg-white border-r border-stone-200 flex flex-col z-50"
        >
            {/* Logo */}
            <div className="flex items-center gap-2.5 px-4 py-3.5 border-b border-stone-100">
                <div className="w-7 h-7 rounded-lg bg-stone-900 text-white flex items-center justify-center shrink-0">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="12" cy="12" r="10" />
                        <path d="M12 16v-4" />
                        <path d="M12 8h.01" />
                    </svg>
                </div>
                <span className="font-semibold text-[13px] text-stone-900 tracking-tight">AI Support</span>
            </div>

            {/* Nav */}
            <nav className="flex-1 px-2 py-2 overflow-y-auto">
                {sections.map((section) => (
                    <div key={section.label} className="mb-3">
                        <p className="text-[9.5px] font-bold text-stone-400 uppercase tracking-[0.08em] px-2.5 mb-1 mt-1">
                            {section.label}
                        </p>
                        {section.items.map((item) => {
                            const active = pathname === item.href;
                            return (
                                <Link
                                    key={item.href}
                                    href={item.href}
                                    className={`flex items-center gap-2 px-2.5 py-[6px] rounded-md text-[12.5px] mb-px transition-colors ${active
                                        ? 'bg-stone-100 text-stone-900 font-medium'
                                        : 'text-stone-500 hover:bg-stone-50 hover:text-stone-700'
                                        }`}
                                >
                                    <item.icon size={15} strokeWidth={active ? 2.2 : 1.8} />
                                    <span>{item.label}</span>
                                </Link>
                            );
                        })}
                    </div>
                ))}
            </nav>

            {/* Footer — Custom User Profile (No Clerk Branding) */}
            <div className="px-2 py-2 border-t border-stone-100 mt-auto">
                <UserProfileMenu />
            </div>
        </aside>
    );
}
