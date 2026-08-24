'use client';

// An empty list means the widget serves nobody.

import { useState } from 'react';
import { Plus, ShieldAlert, Trash2 } from '../../../../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { Panel } from '@repo/ui/card';
import { ErrorState } from '@repo/ui/error-state';
import { Input } from '@repo/ui/field';
import { Skeleton } from '@repo/ui/skeleton';
import { MAX_ORIGINS, admits, describeProblem, normaliseEntry, normaliseOrigin } from './originRules';
import { useOrigins } from './useOrigins';

function Rules() {
    return (
        <ul className="space-y-1.5 text-[11px] leading-relaxed text-muted">
            <li>
                <span className="font-medium text-foreground">The widget appears only on registered domains.</span>{' '}
                Anywhere else it shows nothing, and the browser console names the domain to register.
            </li>
            <li>
                <span className="font-medium text-foreground">Subdomains need a wildcard.</span>{' '}
                <code className="font-mono">*.example.com</code> admits{' '}
                <code className="font-mono">shop.example.com</code> but not{' '}
                <code className="font-mono">example.com</code> — register the apex separately if you
                serve it.
            </li>
            <li>
                <span className="font-medium text-foreground">A bare host admits http and https.</span>{' '}
                <code className="font-mono">shop.example.com</code> or{' '}
                <code className="font-mono">localhost:3001</code> is enough. Write{' '}
                <code className="font-mono">https://</code> yourself only to insist on it. A
                non-default port is part of the origin and must be written out.
            </li>
            <li>
                <span className="font-medium text-foreground">This dashboard is always allowed,</span>{' '}
                so the Playground and the Testing tab work without it. A local test page on another
                port has to be registered like any site.
            </li>
            <li>
                <span className="font-medium text-foreground">Removing a domain is immediate,</span>{' '}
                including for visitors already chatting.
            </li>
        </ul>
    );
}

function AddForm({ onAdd, existing, disabled }: {
    onAdd: (raw: string) => void; existing: string[]; disabled: boolean;
}) {
    const [value, setValue] = useState('');
    const [problem, setProblem] = useState<string | null>(null);

    const preview = normaliseEntry(value);

    const submit = (event: React.FormEvent) => {
        event.preventDefault();
        const found = describeProblem(value, existing);
        if (found) {
            setProblem(found.reason);
            return;
        }
        setProblem(null);
        onAdd(value);
        setValue('');
    };

    return (
        <form onSubmit={submit} className="space-y-1.5">
            <div className="flex items-center gap-2">
                <Input
                    className="flex-1"
                    value={value}
                    onChange={(e) => { setValue(e.target.value); setProblem(null); }}
                    placeholder="shop.example.com or *.example.com"
                    aria-label="Domain to register"
                    error={problem ?? undefined}
                    inputClassName="font-mono"
                />
                <Button type="submit" variant="primary" size="sm" icon={<Plus size={13} />} disabled={disabled}>
                    Register
                </Button>
            </div>

            {!problem && preview && preview !== value.trim() ? (
                <p className="text-[11px] text-muted">
                    Stored as <code className="font-mono text-foreground">{preview}</code>
                </p>
            ) : null}
        </form>
    );
}

function OriginRow({ entry, onRemove, disabled }: {
    entry: string; onRemove: (entry: string) => void; disabled: boolean;
}) {
    return (
        <li className="flex items-center justify-between gap-3 border-b border-ghost py-2 last:border-0">
            <code className="font-mono text-[11px] text-foreground">{entry}</code>
            <Button
                variant="ghost"
                size="sm"
                icon={<Trash2 size={12} />}
                aria-label={`Remove ${entry}`}
                disabled={disabled}
                onClick={() => onRemove(entry)}
            >
                Remove
            </Button>
        </li>
    );
}

function ThisOrigin({ origins, hostUrl }: { origins: string[]; hostUrl: string }) {
    const origin = normaliseOrigin(hostUrl);

    // Not a <p>: a div inside a p makes the browser close it early and React report a hydration error.
    return (
        <div className="text-[11px] leading-relaxed text-muted">
            <p>
                This dashboard (<code className="font-mono text-foreground">{origin ?? hostUrl}</code>) is
                always allowed. Your storefront is a different domain, and it is the one to register.
            </p>
            <SiteCheck origins={origins} dashboardOrigin={origin} />
        </div>
    );
}

function SiteCheck({ origins, dashboardOrigin }: { origins: string[]; dashboardOrigin: string | null }) {
    const [candidate, setCandidate] = useState('');
    const origin = normaliseOrigin(candidate);
    const via = origin ? admits(origins, origin, dashboardOrigin) : null;

    return (
        <span className="mt-1.5 flex flex-wrap items-center gap-2">
            <span>check a page:</span>
            <Input
                className="w-64"
                value={candidate}
                onChange={(e) => setCandidate(e.target.value)}
                placeholder="https://shop.example.com/products"
                aria-label="Page address to check against the list"
                inputClassName="font-mono"
            />
            {candidate.trim() ? (
                origin ? (
                    via
                        ? <Badge tone="success">admitted via {via}</Badge>
                        : <Badge tone="danger">not admitted — register {origin.split('://')[1]}</Badge>
                ) : <Badge tone="warning">not a web address</Badge>
            ) : null}
        </span>
    );
}

export default function OriginAllowlist({ agentId, hostUrl }: { agentId: string; hostUrl: string }) {
    const { origins, status, error, loaded, canWrite, isFull, add, remove, retry } = useOrigins(agentId);

    return (
        <Panel
            title="Registered domains"
            hint={`The websites this agent's chat can appear on, up to ${MAX_ORIGINS}.`}
            action={
                !loaded
                    ? null
                    : origins.length > 0
                        ? <Badge tone="success">{origins.length} registered</Badge>
                        : <Badge tone="danger">Serving nobody</Badge>
            }
        >
            {status === 'loading' ? (
                <Skeleton className="h-24 w-full" />
            ) : !loaded ? (
                // No form after a failed read: a save would replace every saved domain with just the typed one.
                <ErrorState
                    variant="block"
                    title="The registered domains could not be loaded"
                    message={error ?? 'The list did not arrive.'}
                    detail="Domains can be added or removed once the list loads."
                    onRetry={retry}
                />
            ) : (
                <div className="space-y-4">
                    {origins.length === 0 ? (
                        <div className="flex gap-2.5 rounded-xl border border-danger/20 bg-danger/10 p-3">
                            <ShieldAlert size={16} className="mt-0.5 shrink-0 text-danger" />
                            <p className="text-[11px] leading-relaxed text-muted">
                                <span className="font-semibold text-danger">
                                    No domain is registered, so this widget answers nobody.
                                </span>{' '}
                                Register your storefront&apos;s domain and the widget appears on its next
                                page load.
                            </p>
                        </div>
                    ) : (
                        <ul>
                            {origins.map((entry) => (
                                <OriginRow key={entry} entry={entry} onRemove={remove} disabled={!canWrite} />
                            ))}
                        </ul>
                    )}

                    <AddForm onAdd={add} existing={origins} disabled={!canWrite || isFull} />
                    {error ? <p className="text-[11px] text-danger">{error}</p> : null}
                    <ThisOrigin origins={origins} hostUrl={hostUrl} />
                    <Rules />
                </div>
            )}
        </Panel>
    );
}
