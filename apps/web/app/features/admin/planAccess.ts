import type { AdminPlan } from '../../lib/api';

export interface PlanChoice {
    slug: string;
    name: string;
}

// Plans on sale, in the catalogue's order; packs are not plans and never gate a model.
export function planChoices(plans: AdminPlan[]): PlanChoice[] {
    return plans
        .filter((plan) => plan.kind === 'plan' && plan.is_active)
        .map((plan) => ({ slug: plan.slug, name: plan.name }));
}

export function isTicked(allowed: string[] | null, slug: string): boolean {
    return allowed === null || allowed.includes(slug);
}

// Every plan ticked goes back to null, so a plan added later is open too; the server refuses an empty list.
export function toggled(allowed: string[] | null, slug: string, choices: PlanChoice[]): string[] | null {
    const current = allowed ?? choices.map((c) => c.slug);
    const next = current.includes(slug) ? current.filter((s) => s !== slug) : [...current, slug];
    if (choices.every((c) => next.includes(c.slug))) return null;
    return choices.map((c) => c.slug).filter((s) => next.includes(s))
        .concat(next.filter((s) => !choices.some((c) => c.slug === s)));
}

export function onlyTicked(allowed: string[] | null, slug: string, choices: PlanChoice[]): boolean {
    const ticked = choices.filter((c) => isTicked(allowed, c.slug));
    return ticked.length === 1 && ticked[0]!.slug === slug;
}
