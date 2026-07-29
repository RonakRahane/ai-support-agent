"use client";

// Renders a placeholder until mounted so server and client markup match.

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { MoonIcon, SunIcon } from "../icons";

export function ThemeToggle() {
    const { theme, setTheme } = useTheme();
    const [mounted, setMounted] = useState(false);

    useEffect(() => {
        setMounted(true);
    }, []);

    if (!mounted) {
        return <div className="w-8 h-8" />;
    }

    return (
        <button
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            className="flex items-center justify-center w-9 h-9 rounded-lg text-muted hover:bg-surface-hover hover:text-foreground transition-colors duration-150"
            aria-label="Toggle theme"
        >
            {theme === "dark" ? <SunIcon size={18} /> : <MoonIcon size={18} />}
        </button>
    );
}
