'use client';

// Heights are measured, never auto, so scaled ancestors cannot skew them.

import {
    createContext, forwardRef, useCallback, useContext, useEffect, useId, useLayoutEffect, useRef, useState,
    type ButtonHTMLAttributes, type HTMLAttributes, type ReactNode,
} from 'react';
import { AnimatePresence, motion, type Transition } from 'framer-motion';
import { cn } from '@repo/ui/cn';
import {
    AlertTriangle, Brain, Check, ChevronRight, Circle, FileText, Globe, History, MessageSquare, Pencil, Search, ShieldCheck,
    Sparkles, Store, User, Wrench,
} from './glyphs';

// useLayoutEffect warns during server rendering, and client components still server-render in Next.
const useIsoLayoutEffect = typeof window !== 'undefined' ? useLayoutEffect : useEffect;

const spring = {
    fast: { type: 'spring', duration: 0.22, bounce: 0 } as Transition,
    moderate: { type: 'spring', duration: 0.4, bounce: 0.1 } as Transition,
    slow: { type: 'spring', duration: 0.55, bounce: 0.15 } as Transition,
};

const weight = {
    normal: '"wght" 400',
    medium: '"wght" 500',
    semibold: '"wght" 600',
};

export const STEP_ICONS = {
    alert: AlertTriangle, dot: Circle, brain: Brain, check: Check, file: FileText, globe: Globe, history: History,
    message: MessageSquare, pencil: Pencil, search: Search, shield: ShieldCheck, sparkles: Sparkles, store: Store,
    user: User, tool: Wrench,
} as const;
export type StepIconName = keyof typeof STEP_ICONS;

export function DotMatrix({ className }: { className?: string }) {
    return (
        <span aria-hidden="true" className={cn('dot-matrix', className)}>
            {Array.from({ length: 9 }, (_, i) => <i key={i} />)}
        </span>
    );
}

type Size = 'default' | 'compact';
const SizeContext = createContext<Size>('default');
const OpenContext = createContext<{ open: boolean; panelId: string }>({ open: false, panelId: '' });
const ToggleContext = createContext<() => void>(() => {});

interface TriggerRowProps extends ButtonHTMLAttributes<HTMLButtonElement> {
    open: boolean;
    panelId: string;
    onToggle: () => void;
    children: ReactNode;
}

const TriggerRow = forwardRef<HTMLButtonElement, TriggerRowProps>(
    ({ open, panelId, onToggle, children, className, ...props }, ref) => {
        const size = useContext(SizeContext);
        const [hovered, setHovered] = useState(false);
        const highlighted = open || hovered;
        return (
            <div className="relative w-fit" onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}>
                <AnimatePresence>
                    {hovered && (
                        <motion.div
                            className="absolute inset-0 rounded-lg bg-surface-hover pointer-events-none"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            exit={{ opacity: 0, transition: spring.fast }}
                            transition={{ duration: 0.08 }}
                        />
                    )}
                </AnimatePresence>
                <button
                    ref={ref}
                    type="button"
                    aria-expanded={open}
                    aria-controls={panelId}
                    onClick={onToggle}
                    className={cn(
                        'relative z-10 flex items-center gap-2 rounded-lg px-2 cursor-pointer outline-none select-none',
                        size === 'compact' ? 'py-1' : 'py-1.5',
                        'focus-visible:ring-2 focus-visible:ring-subtle',
                        className,
                    )}
                    {...props}
                >
                    <span className={cn('inline-grid text-left', size === 'compact' ? 'text-[12px]' : 'text-[13px]')}>
                        <span className="col-start-1 row-start-1 invisible" style={{ fontVariationSettings: weight.semibold }} aria-hidden="true">
                            {children}
                        </span>
                        <span
                            className={cn('col-start-1 row-start-1 transition-colors duration-100', highlighted ? 'text-foreground' : 'text-muted')}
                            style={{ fontVariationSettings: open ? weight.semibold : weight.normal }}
                        >
                            {children}
                        </span>
                    </span>
                    <motion.span className="shrink-0 inline-flex" animate={{ rotate: open ? 90 : 0 }} transition={spring.fast}>
                        <ChevronRight size={size === 'compact' ? 12 : 14} className={cn('transition-colors duration-100', highlighted ? 'text-foreground' : 'text-muted')} />
                    </motion.span>
                </button>
            </div>
        );
    },
);
TriggerRow.displayName = 'ThinkingStepsTriggerRow';

function CollapsePanel({ open, id, children }: { open: boolean; id: string; children: ReactNode }) {
    const size = useContext(SizeContext);
    const innerRef = useRef<HTMLDivElement | null>(null);
    const roRef = useRef<ResizeObserver | null>(null);
    const [contentHeight, setContentHeight] = useState<number | null>(null);
    const needsSnap = useRef(open);

    const measureRef = useCallback((el: HTMLDivElement | null) => {
        roRef.current?.disconnect();
        roRef.current = null;
        innerRef.current = el;
        if (!el) return;
        if (el.offsetHeight > 0) setContentHeight(el.offsetHeight);
        const ro = new ResizeObserver(() => { if (el.offsetHeight > 0) setContentHeight(el.offsetHeight); });
        ro.observe(el);
        roRef.current = ro;
    }, []);

    useIsoLayoutEffect(() => {
        if (open && innerRef.current && innerRef.current.offsetHeight > 0) setContentHeight(innerRef.current.offsetHeight);
    }, [open]);
    useEffect(() => { if (contentHeight !== null) needsSnap.current = false; }, [contentHeight]);

    const [exitComplete, setExitComplete] = useState(!open);
    if (open && exitComplete) setExitComplete(false);

    return (
        <div id={id} hidden={!open && exitComplete}>
            <motion.div
                className="overflow-hidden"
                initial={{ height: open ? 'auto' : 0 }}
                animate={{ height: open ? contentHeight ?? 0 : 0 }}
                transition={needsSnap.current ? { duration: 0 } : { ...spring.moderate, bounce: 0 }}
                onAnimationComplete={() => { if (!open) setExitComplete(true); }}
            >
                <div ref={measureRef} className={cn('px-2 pb-2 pt-1 text-muted', size === 'compact' ? 'text-[12px]' : 'text-[13px]')}>
                    {children}
                </div>
            </motion.div>
        </div>
    );
}

interface ThinkingStepsProps extends HTMLAttributes<HTMLDivElement> {
    size?: Size;
    defaultOpen?: boolean;
    open?: boolean;
    onOpenChange?: (open: boolean) => void;
    children: ReactNode;
}

const ThinkingSteps = forwardRef<HTMLDivElement, ThinkingStepsProps>(
    ({ size, defaultOpen = true, open, onOpenChange, children, className, ...props }, ref) => {
        const [internalOpen, setInternalOpen] = useState(defaultOpen);
        const isOpen = open ?? internalOpen;
        const panelId = useId();
        const toggle = () => {
            const next = !isOpen;
            if (open === undefined) setInternalOpen(next);
            onOpenChange?.(next);
        };
        const outer = useContext(SizeContext);
        return (
            <SizeContext.Provider value={size ?? outer}>
                <ToggleContext.Provider value={toggle}>
                    <OpenContext.Provider value={{ open: isOpen, panelId }}>
                        <div ref={ref} className={cn('max-w-full', className)} {...props}>{children}</div>
                    </OpenContext.Provider>
                </ToggleContext.Provider>
            </SizeContext.Provider>
        );
    },
);
ThinkingSteps.displayName = 'ThinkingSteps';

const ThinkingStepsHeader = forwardRef<HTMLButtonElement, Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children' | 'onToggle'> & { children?: ReactNode }>(
    ({ children = 'Thinking', className, ...props }, ref) => {
        const { open, panelId } = useContext(OpenContext);
        const toggle = useContext(ToggleContext);
        return (
            <TriggerRow ref={ref} open={open} panelId={panelId} onToggle={toggle} className={className} {...props}>
                {children}
            </TriggerRow>
        );
    },
);
ThinkingStepsHeader.displayName = 'ThinkingStepsHeader';

const ThinkingStepsContent = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
    ({ children, className, ...props }, ref) => {
        const { open, panelId } = useContext(OpenContext);
        return (
            <CollapsePanel open={open} id={panelId}>
                <div ref={ref} className={cn('flex flex-col', className)} {...props}>{children}</div>
            </CollapsePanel>
        );
    },
);
ThinkingStepsContent.displayName = 'ThinkingStepsContent';

export type StepStatus = 'complete' | 'active' | 'pending';

interface ThinkingStepProps {
    icon?: StepIconName;
    label: string;
    description?: string;
    aside?: string;
    status?: StepStatus;
    delay?: number;
    isLast?: boolean;
    children?: ReactNode;
    className?: string;
}

function useMeasuredHeight() {
    const roRef = useRef<ResizeObserver | null>(null);
    const [height, setHeight] = useState<number | null>(null);
    const ref = useCallback((el: HTMLDivElement | null) => {
        roRef.current?.disconnect();
        roRef.current = null;
        if (!el) return;
        const sync = () => { if (el.offsetHeight > 0) setHeight(el.offsetHeight); };
        sync();
        const ro = new ResizeObserver(sync);
        ro.observe(el);
        roRef.current = ro;
    }, []);
    return [ref, height] as const;
}

function ThinkingStep({
    icon = 'dot', label, description, aside, status = 'complete', delay = 0.08, isLast = false, children, className,
}: ThinkingStepProps) {
    const size = useContext(SizeContext);
    const [stepRef, stepHeight] = useMeasuredHeight();
    if (status === 'pending') return null;
    const Icon = STEP_ICONS[icon];
    const active = status === 'active';
    const text = size === 'compact' ? 'text-[12px]' : 'text-[13px]';

    return (
        <motion.div
            className={cn('relative z-10 overflow-hidden', className)}
            initial={{ height: 0 }}
            animate={{ height: stepHeight ?? 0 }}
            transition={spring.slow}
        >
            <motion.div ref={stepRef} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.24, delay, ease: 'easeOut' }}>
                <div className="flex gap-2.5 px-2 py-1.5">
                    <div className="flex flex-col items-center shrink-0 w-[14px]">
                        <div className="pt-0.5">
                            {icon === 'dot' ? (
                                <div className="w-[14px] h-[14px] flex items-center justify-center">
                                    <div className={cn('w-1.5 h-1.5 rounded-full', active ? 'bg-foreground' : 'bg-muted/60')} />
                                </div>
                            ) : (
                                <Icon
                                    size={size === 'compact' ? 12 : 14}
                                    strokeWidth={1.5}
                                    className={active ? 'text-foreground' : 'text-muted'}
                                />
                            )}
                        </div>
                        {!isLast && <div className="flex-1 w-px bg-ghost mt-1" />}
                    </div>
                    <div className="flex-1 flex flex-col gap-1 min-w-0">
                        <span className="flex items-baseline justify-between gap-3">
                            <span className={cn(text, 'leading-tight text-foreground')} style={{ fontVariationSettings: weight.medium }}>
                                {label}{active && '…'}
                            </span>
                            {aside && <span className="text-[11px] font-mono tabular-nums text-muted shrink-0">{aside}</span>}
                        </span>
                        {description && <span className={cn(text, 'text-muted leading-relaxed')}>{description}</span>}
                        {children}
                    </div>
                </div>
            </motion.div>
        </motion.div>
    );
}

export { ThinkingSteps, ThinkingStepsHeader, ThinkingStepsContent, ThinkingStep };
