'use client';

// The size is saved in a cookie so the server draws it in the first frame.

import { createContext, useContext, useState, useCallback, useEffect } from 'react';
import {
    DEFAULT_SIZE, isToggleShortcut, isTyping, shownWidth, sizeCookie, toggled, type SidebarSize,
} from './sidebarSize';

interface SidebarContextType {
    width: number;
    collapsed: boolean;
    size: SidebarSize;
    resize: (next: SidebarSize) => void;
    toggleCollapsed: () => void;
    mobileOpen: boolean;
    setMobileOpen: (open: boolean) => void;
}

const SidebarContext = createContext<SidebarContextType>({
    width: shownWidth(DEFAULT_SIZE),
    collapsed: false,
    size: DEFAULT_SIZE,
    resize: () => { },
    toggleCollapsed: () => { },
    mobileOpen: false,
    setMobileOpen: () => { },
});

export const useSidebar = () => useContext(SidebarContext);

export function SidebarProvider({
    initialSize = DEFAULT_SIZE,
    children,
}: {
    initialSize?: SidebarSize;
    children: React.ReactNode;
}) {
    const [size, setSize] = useState(initialSize);
    const [mobileOpen, setMobileOpen] = useState(false);

    useEffect(() => {
        try {
            document.cookie = sizeCookie(size);
        } catch { /* cookies blocked: the size lasts this visit */ }
    }, [size]);

    const toggleCollapsed = useCallback(() => setSize(toggled), []);

    useEffect(() => {
        const onKey = (event: KeyboardEvent) => {
            if (event.defaultPrevented || !isToggleShortcut(event)) return;
            if (isTyping(event.target as HTMLElement | null)) return;
            event.preventDefault();
            toggleCollapsed();
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [toggleCollapsed]);

    return (
        <SidebarContext.Provider value={{
            width: shownWidth(size),
            collapsed: size.collapsed,
            size,
            resize: setSize,
            toggleCollapsed,
            mobileOpen,
            setMobileOpen,
        }}>
            {children}
        </SidebarContext.Provider>
    );
}
