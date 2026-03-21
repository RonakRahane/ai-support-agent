'use client';

import { useState, useEffect, useCallback } from 'react';

/**
 * Like useState, but persisted to localStorage.
 * - SSR-safe: returns `defaultValue` on server, hydrates from storage on mount.
 * - Writes through on every set.
 * - Fires a custom 'widget-config-change' event so other tabs/components can react.
 */
export function usePersistedState<T>(
  key: string,
  defaultValue: T,
): [T, (value: T | ((prev: T) => T)) => void] {
  const [state, setState] = useState<T>(defaultValue);
  const [hydrated, setHydrated] = useState(false);

  // Hydrate from localStorage on mount (client only)
  useEffect(() => {
    try {
      const stored = localStorage.getItem(key);
      if (stored !== null) {
        setState(JSON.parse(stored));
      }
    } catch {
      // Corrupted data — fall back to default
    }
    setHydrated(true);
  }, [key]);

  // Persist on change (skip the initial hydration write)
  const setPersisted = useCallback(
    (value: T | ((prev: T) => T)) => {
      setState((prev) => {
        const next = value instanceof Function ? value(prev) : value;
        try {
          localStorage.setItem(key, JSON.stringify(next));
          // Notify other components on the same page
          window.dispatchEvent(new CustomEvent('widget-config-change', { detail: { key, value: next } }));
        } catch {
          // Storage full or unavailable
        }
        return next;
      });
    },
    [key],
  );

  return [state, setPersisted];
}

// ─── Storage key constant ────────────────────────────────────
export const WIDGET_CONFIG_KEY = 'sa_widget_config';

// ─── Config shape ────────────────────────────────────────────
export interface WidgetConfig {
  shape: string;
  style: string;
  color1: string;
  color2: string;
  icon: string;
  iconColor: string;
  size: number;
  hasRings: boolean;
  shadow: boolean;
  greeting: string;
}

export const DEFAULT_WIDGET_CONFIG: WidgetConfig = {
  shape: 'flower',
  style: 'noise',
  color1: '#a855f7',
  color2: '#3b82f6',
  icon: 'chat',
  iconColor: '#ffffff',
  size: 72,
  hasRings: false,
  shadow: true,
  greeting: 'Hi there 👋 How can I help you today?',
};

/**
 * Read the saved widget config directly (for non-hook contexts).
 */
export function getSavedWidgetConfig(): WidgetConfig {
  if (typeof window === 'undefined') return DEFAULT_WIDGET_CONFIG;
  try {
    const stored = localStorage.getItem(WIDGET_CONFIG_KEY);
    if (stored) return { ...DEFAULT_WIDGET_CONFIG, ...JSON.parse(stored) };
  } catch {
    // fall through
  }
  return DEFAULT_WIDGET_CONFIG;
}
