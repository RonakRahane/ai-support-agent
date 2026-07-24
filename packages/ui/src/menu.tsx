"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { ButtonHTMLAttributes, ReactNode, RefObject } from "react";
import { cn } from "./cn";

export interface MenuControls {
  open: boolean;
  toggle: () => void;
  close: () => void;
  containerRef: RefObject<HTMLDivElement | null>;
  triggerProps: {
    "aria-haspopup": "menu";
    "aria-expanded": boolean;
    "aria-controls": string;
    onClick: () => void;
  };
  panelProps: { id: string };
}

// A fixed name instead of useId, so the panel id matches between server and client; one menu per name.
export function useMenu(name?: string): MenuControls {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const generated = useId();
  const id = name ? `menu-${name}` : generated;

  const close = useCallback(() => setOpen(false), []);
  const toggle = useCallback(() => setOpen((v) => !v), []);

  useEffect(() => {
    if (!open) return;

    const onPointerDown = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      const trigger = containerRef.current?.querySelector<HTMLElement>("[aria-haspopup='menu']");
      trigger?.focus();
    };

    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return {
    open,
    toggle,
    close,
    containerRef,
    triggerProps: {
      "aria-haspopup": "menu",
      "aria-expanded": open,
      "aria-controls": id,
      onClick: toggle,
    },
    panelProps: { id },
  };
}

const WIDTH = {
  sm: "w-44",
  md: "w-56",
  lg: "w-64",
} as const;

export interface MenuPanelProps {
  id: string;
  align?: "left" | "right";
  placement?: "bottom" | "top";
  width?: keyof typeof WIDTH;
  label: string;
  className?: string;
  children: ReactNode;
}

export function MenuPanel({
  id,
  align = "left",
  placement = "bottom",
  width = "sm",
  label,
  className,
  children,
}: MenuPanelProps) {
  return (
    <div
      id={id}
      role="menu"
      aria-label={label}
      className={cn(
        "absolute z-50 rounded-xl border border-ghost bg-surface py-1 shadow-2xl",
        WIDTH[width],
        align === "right" ? "right-0" : "left-0",
        placement === "top" ? "bottom-full mb-2" : "top-full mt-1.5",
        className,
      )}
    >
      {children}
    </div>
  );
}

export interface MenuItemProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "className"> {
  icon?: ReactNode;
  tone?: "default" | "danger";
  selected?: boolean;
  trailing?: ReactNode;
  children: ReactNode;
}

export function MenuItem({
  icon,
  tone = "default",
  selected = false,
  trailing,
  children,
  ...rest
}: MenuItemProps) {
  return (
    <button
      type="button"
      role="menuitem"
      aria-checked={selected || undefined}
      className={cn(
        "flex w-full items-center gap-2 px-3 py-2 text-left text-[12px] transition-colors",
        "focus-visible:outline-none focus-visible:bg-surface-hover",
        tone === "danger"
          ? "text-danger hover:bg-danger/10"
          : selected
            ? "bg-surface-hover font-medium text-foreground"
            : "text-foreground hover:bg-surface-hover",
      )}
      {...rest}
    >
      {icon}
      <span className="min-w-0 flex-1 truncate">{children}</span>
      {trailing}
    </button>
  );
}

export function MenuSection({ title, trailing }: { title: string; trailing?: ReactNode }) {
  return (
    <div className="flex items-center justify-between border-b border-ghost/50 px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
      <span>{title}</span>
      {trailing}
    </div>
  );
}

export function MenuSeparator() {
  return <div role="none" className="my-1 border-t border-ghost" />;
}
