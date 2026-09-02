import { Badge } from '@repo/ui/badge';

import type { LearningLine } from '../features/improvement/learning';

export function LearningStatus({ line, className = '' }: { line: LearningLine | null; className?: string }) {
    if (!line) return null;
    return (
        <div className={`flex flex-wrap items-baseline gap-x-2 gap-y-1 text-[12px] ${className}`}>
            <Badge tone={line.tone}>{line.title}</Badge>
            {line.detail && <span className="text-muted">{line.detail}</span>}
        </div>
    );
}
