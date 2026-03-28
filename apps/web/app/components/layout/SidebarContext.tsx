'use client';

import { createContext, useContext, useState, useCallback, useEffect } from 'react';

export const COLLAPSED_WIDTH = 56;
export const EXPANDED_WIDTH = 230;

interface SidebarContextType {
    width: number;
    collapsed: boolean;
    toggleCollapsed: () => void;
}

const SidebarContext = createContext<SidebarContextType>({
    width: EXPANDED_WIDTH,
    collapsed: false,
    toggleCollapsed: () => { },
});

export const useSidebar = () => useContext(SidebarContext);

const COLLAPSED_KEY = 'sidebar_collapsed';

export function SidebarProvider({ children }: { children: React.ReactNode }) {
    const [collapsed, setCollapsed] = useState(false);

    useEffect(() => {
        try {
            if (localStorage.getItem(COLLAPSED_KEY) === 'true') setCollapsed(true);
        } catch { /* */ }
    }, []);

    const toggleCollapsed = useCallback(() => {
        setCollapsed(prev => {
            const next = !prev;
            try { localStorage.setItem(COLLAPSED_KEY, String(next)); } catch { /* */ }
            return next;
        });
    }, []);

    const width = collapsed ? COLLAPSED_WIDTH : EXPANDED_WIDTH;

    return (
        <SidebarContext.Provider value={{ width, collapsed, toggleCollapsed }}>
            {children}
        </SidebarContext.Provider>
    );
}
