'use client';

// Sits beside a list row, never inside it, because the row is a button too.

import { IconButton } from '@repo/ui/icon-button';
import { cn } from '@repo/ui/cn';
import { Trash2 } from '../glyphs';

export function RowDeleteButton({ label, onClick, className }: {
    label: string;
    onClick: () => void;
    className?: string;
}) {
    return (
        <span
            className={cn(
                'transition-opacity duration-150 ease-out motion-reduce:transition-none',
                'pointer-fine:opacity-0 pointer-fine:group-hover:opacity-100 pointer-fine:focus-within:opacity-100',
                className,
            )}
        >
            <IconButton label={label} tone="danger" icon={<Trash2 size={14} />} onClick={onClick} />
        </span>
    );
}
