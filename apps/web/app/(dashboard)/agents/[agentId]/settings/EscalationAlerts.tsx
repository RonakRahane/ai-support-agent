'use client';

import { Input } from '@repo/ui/field';

const ROW = 'border-t border-ghost pt-4 first:border-0 first:pt-0';

export function EscalationAlerts({ enabled, email, onChange }: {
    enabled: boolean;
    email: string;
    onChange: (patch: { escalation_alerts_enabled?: boolean; escalation_email?: string }) => void;
}) {
    return (
        <div className={ROW}>
            <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                    <p className="text-[13px] font-medium text-foreground">
                        Hand-off email alerts
                    </p>
                    <p className="mt-1 max-w-prose text-[12px] leading-relaxed text-muted">
                        Send an email with the customer&apos;s question and a link to the ticket whenever this agent hands off to a person.
                    </p>
                </div>

                <label className="flex shrink-0 cursor-pointer items-center gap-2 text-[12px] text-muted">
                    <input
                        type="checkbox"
                        className="size-4 accent-foreground"
                        checked={enabled}
                        onChange={(event) => onChange({ escalation_alerts_enabled: event.target.checked })}
                    />
                    {enabled ? 'On' : 'Off'}
                </label>
            </div>

            {enabled && (
                <div className="mt-3 max-w-md">
                    <Input
                        type="email"
                        label="Alert email"
                        hint="Leave blank to use your verified account signup email."
                        placeholder="support@yourcompany.com"
                        value={email}
                        onChange={(event) => onChange({ escalation_email: event.target.value })}
                    />
                </div>
            )}
        </div>
    );
}

