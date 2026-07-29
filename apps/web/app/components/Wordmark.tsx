import { cn } from '@repo/ui/cn';
import { BRAND } from '../lib/brand';

export function Wordmark({ className }: { className?: string }) {
    return (
        <span className={cn('font-brand font-medium tracking-[-0.03em] text-foreground select-none', className)}>
            {BRAND}
        </span>
    );
}
