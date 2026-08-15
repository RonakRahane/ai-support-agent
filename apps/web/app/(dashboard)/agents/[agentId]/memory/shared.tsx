'use client';

import { AlertTriangle } from '../../../../components/glyphs';
import { ErrorState } from '@repo/ui/error-state';

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
    return <ErrorState icon={<AlertTriangle size={15} />} message={message} onRetry={onRetry} />;
}
