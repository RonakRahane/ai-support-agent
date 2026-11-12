import { cn } from '@repo/ui/cn';
import { BRAND } from '../lib/brand';
import { QLetter } from './QMark';

export function Wordmark({ className }: { className?: string }) {
    const hasTextColor = className && (className.includes('text-') || className.includes('!text-'));
    return (
        <span className={cn('font-brand font-medium tracking-[-0.03em] select-none whitespace-nowrap', !hasTextColor && 'text-foreground', className)}>
            <span className="sr-only">{BRAND}</span>
            <span aria-hidden="true">
                <QLetter />
                {BRAND.slice(1)}
            </span>
        </span>
    );
}
