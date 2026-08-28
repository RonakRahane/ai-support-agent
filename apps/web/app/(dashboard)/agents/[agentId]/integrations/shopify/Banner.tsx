import type { ReactNode } from 'react';
import { type Tone, toneSurface } from '@repo/ui/tone';

export function Banner({
    tone,
    icon: Icon,
    children,
    onDismiss,
}: {
    tone: Tone;
    icon: React.ComponentType<{ className?: string }>;
    children: ReactNode;
    onDismiss?: () => void;
}) {
    return (
        <div className={`flex items-start gap-2 rounded-lg border p-3 text-sm ${toneSurface[tone]}`}>
            <Icon className="w-4 h-4 mt-0.5 shrink-0" />
            <div className="flex-1">{children}</div>
            {onDismiss && (
                <button onClick={onDismiss} className="text-xs text-muted hover:text-foreground transition-colors">
                    Dismiss
                </button>
            )}
        </div>
    );
}
