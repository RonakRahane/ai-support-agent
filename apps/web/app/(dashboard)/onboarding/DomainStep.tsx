'use client';

// An empty list allows no domain.

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';
import { Input } from '@repo/ui/field';
import { Skeleton } from '@repo/ui/skeleton';

import { describeProblem, normaliseEntry } from '../agents/[agentId]/settings/deploy/originRules';
import type { useOrigins } from '../agents/[agentId]/settings/deploy/useOrigins';
import { Problem } from './Problem';

type Origins = ReturnType<typeof useOrigins>;

export function DomainStep({ origins }: { origins: Origins }) {
    const [value, setValue] = useState('');
    const [problem, setProblem] = useState<string | null>(null);
    const preview = normaliseEntry(value);

    // Hidden until the list loads: PUT replaces the whole allowlist, so an early save would drop the rest.
    if (origins.status === 'loading') return <Skeleton className="h-24 w-full" />;
    if (!origins.loaded) {
        return (
            <ErrorState
                variant="block"
                title="The registered domains could not be loaded"
                message={origins.error ?? 'The list did not arrive.'}
                detail="Nothing can be registered until it has, because a save sends the whole list."
                onRetry={origins.retry}
            />
        );
    }

    const submit = (event: React.FormEvent) => {
        event.preventDefault();
        const found = describeProblem(value, [...origins.origins]);
        if (found) {
            setProblem(found.reason);
            return;
        }
        setProblem(null);
        origins.add(value);
        setValue('');
    };

    return (
        <form onSubmit={submit} className="space-y-2.5">
            <p className="text-[13px] leading-relaxed text-muted">
                The widget appears only on the domains listed here — an empty list means nobody.
                Add your storefront&apos;s domain, not this dashboard&apos;s.
            </p>
            {origins.origins.length > 0 ? (
                <ul className="space-y-1">
                    {origins.origins.map((entry) => (
                        <li key={entry} className="flex items-center justify-between gap-3 border-b border-ghost py-1.5 last:border-0">
                            <code className="truncate font-mono text-[11px] text-foreground">{entry}</code>
                            <Button
                                variant="ghost"
                                size="sm"
                                aria-label={`Remove ${entry}`}
                                disabled={!origins.canWrite}
                                onClick={() => origins.remove(entry)}
                            >
                                Remove
                            </Button>
                        </li>
                    ))}
                </ul>
            ) : null}
            <div className="flex flex-wrap items-end gap-2">
                <Input
                    label="Domain the widget runs on"
                    hint={preview && preview !== value.trim() ? `Stored as ${preview}` : 'A bare host covers http and https. Use *.example.com for subdomains.'}
                    error={problem ?? undefined}
                    value={value}
                    onChange={(event) => { setValue(event.target.value); setProblem(null); }}
                    placeholder="shop.example.com"
                    inputClassName="font-mono"
                    className="min-w-[220px] flex-1"
                />
                <Button
                    type="submit"
                    variant="primary"
                    loading={origins.status === 'saving'}
                    disabled={origins.isFull || !origins.canWrite}
                >
                    Register
                </Button>
            </div>
            {origins.error ? <Problem message={origins.error} /> : null}
            <p className="text-[11px] leading-relaxed text-muted">
                Removing a domain takes effect immediately, including for visitors already
                chatting.
            </p>
        </form>
    );
}
