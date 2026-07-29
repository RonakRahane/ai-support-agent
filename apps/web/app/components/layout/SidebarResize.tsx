'use client';

import { useRef } from 'react';
import { useSidebar } from './SidebarContext';
import {
    MAX_WIDTH, RAIL_WIDTH, dragTo, keyed, sameSize, shownWidth, type SidebarSize,
} from './sidebarSize';

interface Drag {
    pointerX: number;
    edgeX: number;
    start: SidebarSize;
    last: SidebarSize;
    shell: HTMLElement;
    frame: number;
}

type Resize = (next: SidebarSize) => void;

// A drag moves only the CSS variable, once per frame; only crossing the snap point re-renders.
function useEdgeDrag(size: SidebarSize, resize: Resize) {
    const drag = useRef<Drag | null>(null);

    const begin = (event: React.PointerEvent<HTMLDivElement>) => {
        if (event.button !== 0) return;
        const shell = event.currentTarget.closest<HTMLElement>('[data-sidebar-shell]');
        if (!shell) return;
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        shell.setAttribute('data-resizing', '');
        drag.current = { pointerX: event.clientX, edgeX: shownWidth(size), start: size, last: size, shell, frame: 0 };
    };

    const move = (event: React.PointerEvent<HTMLDivElement>) => {
        const current = drag.current;
        if (!current) return;
        const next = dragTo(current.start, current.edgeX + event.clientX - current.pointerX);
        if (sameSize(next, current.last)) return;
        const crossed = next.collapsed !== current.last.collapsed;
        current.last = next;
        cancelAnimationFrame(current.frame);
        if (crossed) {
            resize(next);
            return;
        }
        current.frame = requestAnimationFrame(() => {
            current.shell.style.setProperty('--sidebar-width', `${shownWidth(next)}px`);
        });
    };

    const end = () => {
        const current = drag.current;
        if (!current) return;
        drag.current = null;
        cancelAnimationFrame(current.frame);
        // Written here too: a cancelled frame may hold the last position, and React skips unchanged state.
        current.shell.style.setProperty('--sidebar-width', `${shownWidth(current.last)}px`);
        current.shell.removeAttribute('data-resizing');
        if (!sameSize(current.last, size)) resize(current.last);
    };

    return { onPointerDown: begin, onPointerMove: move, onPointerUp: end, onPointerCancel: end, onLostPointerCapture: end };
}

export function SidebarResize({ controls }: { controls: string }) {
    const { size, resize, toggleCollapsed } = useSidebar();
    const handlers = useEdgeDrag(size, resize);
    const width = shownWidth(size);

    const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
        const next = keyed(size, event.key);
        if (!next) return;
        event.preventDefault();
        if (!sameSize(next, size)) resize(next);
    };

    return (
        <div
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize sidebar"
            aria-controls={controls}
            aria-valuenow={width}
            aria-valuemin={RAIL_WIDTH}
            aria-valuemax={MAX_WIDTH}
            aria-valuetext={size.collapsed ? 'Collapsed' : `${width} pixels wide`}
            tabIndex={0}
            {...handlers}
            onDoubleClick={toggleCollapsed}
            onKeyDown={onKeyDown}
            className="group/edge absolute inset-y-0 -right-1.5 z-10 w-3 cursor-col-resize touch-none focus-visible:outline-none"
        >
            <span
                aria-hidden
                className="absolute inset-y-10 left-1/2 w-px -translate-x-1/2 bg-transparent transition-colors duration-150 ease-out motion-reduce:transition-none group-hover/edge:bg-subtle group-active/edge:bg-foreground/40 group-focus-visible/edge:w-0.5 group-focus-visible/edge:bg-foreground/60"
            />
        </div>
    );
}
