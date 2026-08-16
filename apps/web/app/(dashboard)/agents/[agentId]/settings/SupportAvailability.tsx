'use client';

import { UserCheck } from '../../../../components/glyphs';
import { availabilityStamp } from '../../../../features/agents/availability';

const ROW = 'border-t border-ghost pt-4 first:border-0 first:pt-0';

export function SupportAvailability({ available, savedAvailable, since, onChange }: {
    available: boolean;
    savedAvailable: boolean | null;
    since: string | null;
    onChange: (next: boolean) => void;
}) {
    const stamp = availabilityStamp(available, savedAvailable, since);
    return (
        <div className={ROW}>
            <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                    <p className="flex items-center gap-2 text-[13px] font-medium text-foreground">
                        <UserCheck size={14} />
                        Someone is available for live chat
                    </p>
                    <p className="mt-1 max-w-prose text-[12px] leading-relaxed text-muted">
                        {available
                            ? 'When the agent cannot answer, the visitor can chat with a person, and the conversation appears in Activity for you to pick up. Turn this off when nobody is available.'
                            : 'When the agent cannot answer, the visitor leaves an email address and a support ticket is created for your team to answer later.'}
                    </p>
                    {stamp && (
                        <p className="mt-1.5 text-[11px] text-muted" title={since ?? undefined}>{stamp}</p>
                    )}
                </div>

                <label className="flex shrink-0 cursor-pointer items-center gap-2 text-[12px] text-muted">
                    <input
                        type="checkbox"
                        className="size-4 accent-foreground"
                        checked={available}
                        onChange={(event) => onChange(event.target.checked)}
                    />
                    {available ? 'Online' : 'Offline'}
                </label>
            </div>
        </div>
    );
}
