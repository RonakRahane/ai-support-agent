'use client';

// A cleared cell falls back to the default and -1 means unlimited; prices shown here are not what Polar charges.

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Check } from '../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';
import {
    errorMessage, PLAN_LIMIT_FIELDS, type AdminPlan, type AdminPlanPatch, type PlanLimitField,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';

const LIMIT_LABEL: Record<PlanLimitField, string> = {
    max_conversations_month: 'Credits / month',
    max_documents: 'Sources',
    max_stores: 'Stores',
    trace_retention_days: 'History (days)',
    max_crawl_pages: 'Crawl pages',
    max_agents: 'Agents',
    max_memory_entries: 'Memory entries',
    max_domains: 'Domains',
    max_note_chars: 'Notes (chars)',
    max_storage_mb: 'Storage (MB)',
};

type Draft = Record<string, string>;

function draftOf(plan: AdminPlan): Draft {
    const d: Draft = {
        name: plan.name,
        price_usd_month: plan.price_usd_month == null ? '' : String(plan.price_usd_month),
        price_usd: plan.price_usd == null ? '' : String(plan.price_usd),
        credits: plan.credits == null ? '' : String(plan.credits),
        polar_product_id: plan.polar_product_id ?? '',
        sort_order: plan.sort_order == null ? '' : String(plan.sort_order),
    };
    for (const f of PLAN_LIMIT_FIELDS) d[f] = plan.limits[f] == null ? '' : String(plan.limits[f]);
    return d;
}

// Sends only changed fields; null clears a limit back to the default.
export function patchFrom(plan: AdminPlan, draft: Draft, flags: { self_improvement: boolean | null; powered_by_badge: boolean | null; is_active: boolean }): AdminPlanPatch {
    const patch: AdminPlanPatch = {};
    const before = draftOf(plan);
    const num = (v: string) => (v.trim() === '' ? null : Number(v));
    if (draft.name !== before.name && draft.name?.trim()) patch.name = draft.name.trim();
    if (draft.polar_product_id !== before.polar_product_id) patch.polar_product_id = draft.polar_product_id?.trim() || null;
    for (const key of ['price_usd_month', 'price_usd', 'credits', 'sort_order'] as const) {
        if (draft[key] !== before[key]) {
            const v = num(draft[key] ?? '');
            if (v === null || Number.isFinite(v)) (patch as Record<string, unknown>)[key] = v;
        }
    }
    for (const f of PLAN_LIMIT_FIELDS) {
        if (draft[f] !== before[f]) {
            const v = num(draft[f] ?? '');
            if (v === null || (Number.isInteger(v) && v >= -1)) patch[f] = v;
        }
    }
    if (flags.self_improvement !== plan.self_improvement) patch.self_improvement = flags.self_improvement ?? undefined;
    if (flags.powered_by_badge !== plan.powered_by_badge) patch.powered_by_badge = flags.powered_by_badge ?? undefined;
    if (flags.is_active !== plan.is_active) patch.is_active = flags.is_active;
    return patch;
}

const CELL = 'w-full rounded-md border border-ghost bg-card px-2 py-1 text-[12px] tabular-nums text-foreground placeholder:text-muted/60 focus:outline-none focus:ring-2 focus:ring-subtle';

function PlanRow({ plan, onSaved }: { plan: AdminPlan; onSaved: (p: AdminPlan) => void }) {
    const api = useApi();
    const [draft, setDraft] = useState<Draft>(() => draftOf(plan));
    const [selfImprovement, setSelfImprovement] = useState(plan.self_improvement);
    const [badge, setBadge] = useState(plan.powered_by_badge);
    const [active, setActive] = useState(plan.is_active);
    const [saving, setSaving] = useState(false);
    const [saved, setSaved] = useState(false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => { setDraft(draftOf(plan)); setSelfImprovement(plan.self_improvement); setBadge(plan.powered_by_badge); setActive(plan.is_active); }, [plan]);

    const patch = patchFrom(plan, draft, { self_improvement: selfImprovement, powered_by_badge: badge, is_active: active });
    const dirty = Object.keys(patch).length > 0;
    const set = (key: string) => (e: React.ChangeEvent<HTMLInputElement>) => { setDraft((d) => ({ ...d, [key]: e.target.value })); setSaved(false); };

    const save = async () => {
        setSaving(true); setError(null);
        try { onSaved(await api.patchAdminPlan(plan.slug, patch)); setSaved(true); }
        catch (err) { setError(errorMessage(err)); }
        finally { setSaving(false); }
    };

    const isPack = plan.kind === 'topup';
    return (
        <tr className={`border-t border-ghost align-top ${active ? '' : 'opacity-60'}`}>
            <td className="py-2 pr-3">
                <input aria-label={`${plan.slug} name`} className={CELL} value={draft.name ?? ''} onChange={set('name')} />
                <p className="mt-1 font-mono text-[10px] text-muted">{plan.slug}{isPack ? ' · pack' : ''}</p>
            </td>
            <td className="py-2 pr-3">
                {isPack ? (
                    <>
                        <input aria-label={`${plan.slug} price`} className={CELL} inputMode="decimal" placeholder="$ once" value={draft.price_usd ?? ''} onChange={set('price_usd')} />
                        <input aria-label={`${plan.slug} credits`} className={`${CELL} mt-1`} inputMode="numeric" placeholder="credits" value={draft.credits ?? ''} onChange={set('credits')} />
                    </>
                ) : (
                    <input aria-label={`${plan.slug} monthly price`} className={CELL} inputMode="decimal" placeholder="$ / month" value={draft.price_usd_month ?? ''} onChange={set('price_usd_month')} />
                )}
            </td>
            {PLAN_LIMIT_FIELDS.map((f) => (
                <td key={f} className="py-2 pr-2">
                    {isPack ? <span className="text-[11px] text-muted">—</span> : (
                        <input
                            aria-label={`${plan.slug} ${LIMIT_LABEL[f]}`}
                            className={CELL}
                            inputMode="numeric"
                            placeholder={plan.defaults ? String(plan.defaults[f]) : ''}
                            title={plan.defaults ? `Default ${plan.defaults[f]}; -1 = unlimited; empty = default` : undefined}
                            value={draft[f] ?? ''}
                            onChange={set(f)}
                        />
                    )}
                </td>
            ))}
            <td className="py-2 pr-2">
                {isPack ? <span className="text-[11px] text-muted">—</span> : (
                    <div className="space-y-1 text-[11px] text-muted">
                        <label className="flex items-center gap-1.5"><input type="checkbox" className="accent-foreground" checked={selfImprovement ?? true} onChange={(e) => { setSelfImprovement(e.target.checked); setSaved(false); }} />Loop</label>
                        <label className="flex items-center gap-1.5"><input type="checkbox" className="accent-foreground" checked={badge ?? false} onChange={(e) => { setBadge(e.target.checked); setSaved(false); }} />Badge</label>
                    </div>
                )}
            </td>
            <td className="py-2 pr-3">
                <input aria-label={`${plan.slug} Polar product id`} className={`${CELL} font-mono`} placeholder="Polar product id" value={draft.polar_product_id ?? ''} onChange={set('polar_product_id')} />
                <label className="mt-1 flex items-center gap-1.5 text-[11px] text-muted"><input type="checkbox" className="accent-foreground" checked={active} onChange={(e) => { setActive(e.target.checked); setSaved(false); }} />On sale</label>
            </td>
            <td className="py-2">
                <div className="flex items-center gap-2">
                    <Button size="sm" variant={dirty ? 'primary' : 'ghost'} disabled={!dirty} loading={saving} onClick={save} className={dirty ? '' : 'border border-ghost'}>Save</Button>
                    {saved && !dirty && <Check size={13} className="text-success" />}
                </div>
                {error && <p role="alert" className="mt-1 max-w-[180px] text-[11px] text-danger">{error}</p>}
            </td>
        </tr>
    );
}

export function PlanCatalogue() {
    const api = useApi();
    const [plans, setPlans] = useState<AdminPlan[] | null>(null);
    const [error, setError] = useState<string | null>(null);

    const load = useCallback(async () => {
        setError(null);
        try { setPlans((await api.listAdminPlans()).plans); }
        catch (err) { setError(errorMessage(err)); }
    }, [api]);
    useEffect(() => { void load(); }, [load]);

    if (error) return <ErrorState icon={<AlertTriangle size={15} />} message={`The plan catalogue could not be read: ${error}`} onRetry={() => void load()} />;
    if (!plans) return <Loading label="Reading the plan catalogue…" size={14} pad="py-6" className="text-xs" />;

    const tiers = plans.filter((p) => p.kind === 'plan');
    const packs = plans.filter((p) => p.kind === 'topup');
    const table = (rows: AdminPlan[]) => (
        <div className="overflow-x-auto -mx-1">
            <table className="w-full min-w-[1180px] text-left">
                <thead>
                    <tr className="text-[10px] font-medium uppercase tracking-wider text-muted">
                        <th className="pb-2 pr-3">Plan</th>
                        <th className="pb-2 pr-3">Price</th>
                        {PLAN_LIMIT_FIELDS.map((f) => <th key={f} className="pb-2 pr-2">{LIMIT_LABEL[f]}</th>)}
                        <th className="pb-2 pr-2">Features</th>
                        <th className="pb-2 pr-3">Polar</th>
                        <th className="pb-2" />
                    </tr>
                </thead>
                <tbody>
                    {rows.map((p) => <PlanRow key={p.slug} plan={p} onSaved={(saved) => setPlans((all) => (all ?? []).map((x) => (x.slug === saved.slug ? saved : x)))} />)}
                </tbody>
            </table>
        </div>
    );

    return (
        <div className="space-y-4 sm:space-y-6">
            <div className="space-y-2">
                <div className="flex items-center gap-2"><h3 className="text-[13px] font-medium text-foreground">Tiers</h3><Badge tone="neutral">{tiers.length}</Badge></div>
                {table(tiers)}
            </div>
            <div className="space-y-2">
                <div className="flex items-center gap-2"><h3 className="text-[13px] font-medium text-foreground">Top-up packs</h3><Badge tone="neutral">{packs.length}</Badge></div>
                {table(packs)}
            </div>
            <p className="text-[11px] leading-relaxed text-muted">
                A cleared limit uses the default (shown greyed); <span className="font-mono">-1</span> is unlimited. Edits apply on the next
                request. Prices here are what the pricing page shows — to change what customers are charged, change the product&apos;s price in
                Polar too.
            </p>
        </div>
    );
}
