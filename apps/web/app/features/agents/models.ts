// Labels are plain text because a native <option> cannot show a badge.

export type ModelTier = 'basic' | 'pro';

export const MODEL_TIERS: readonly ModelTier[] = ['basic', 'pro'];

const TIER_LABELS: Record<ModelTier, string> = { basic: 'Basic', pro: 'Pro' };

export interface PricedModel {
    display_name: string;
    tier: string;
    credits_per_message: number;
    is_default?: boolean;
    locked?: boolean;
    available_on?: string[];
}

export function tierLabel(tier: string | null | undefined): string {
    return TIER_LABELS[tier as ModelTier] ?? TIER_LABELS.basic;
}

export function creditsPerMessage(credits: number): string {
    if (credits <= 0) return 'free';
    return `${credits} credit${credits === 1 ? '' : 's'} / message`;
}

export function modelOptionLabel(model: PricedModel): string {
    const parts = [model.display_name, tierLabel(model.tier), creditsPerMessage(model.credits_per_message)];
    if (model.is_default) parts.push('default');
    if (model.locked) parts.push(plansNote(model.available_on));
    return parts.join(' · ');
}

export function plansNote(plans: string[] | undefined): string {
    return plans?.length ? `upgrade to ${plans.join(' or ')}` : 'not on your plan';
}

// The model a new agent starts on, and the one an agent moves to when its plan loses its model: mirrors
// first_model_for_plan in apps/api billing/model_access.py.
export function planDefaultModel<T extends PricedModel>(models: T[]): T | undefined {
    const open = models.filter((m) => !m.locked);
    return open.find((m) => m.is_default) ?? open[0] ?? models.find((m) => m.is_default) ?? models[0];
}

export function modelCostNote(model: PricedModel | undefined): string {
    if (!model) return 'Each answered message uses credits; the number depends on the model.';
    if (model.credits_per_message <= 0) return `Answers on ${model.display_name} use no credits.`;
    return `Each answered message on ${model.display_name} uses ${model.credits_per_message} credit${model.credits_per_message === 1 ? '' : 's'}. Pro models cost more per answer.`;
}

const BRANDS: Record<string, string> = {
    deepseek: 'DeepSeek', claude: 'Claude', gpt: 'GPT', gemini: 'Gemini', llama: 'Llama',
    mistral: 'Mistral', qwen: 'Qwen', grok: 'Grok', kimi: 'Kimi', glm: 'GLM',
};

// Catalogue name when known, else a tidied id ("deepseek/deepseek-v4-flash-0731" → "DeepSeek V4 Flash").
export function modelName(id: string | null | undefined, catalogue: Record<string, string> = {}): string | null {
    if (!id) return null;
    if (catalogue[id]) return catalogue[id]!;
    const slug = id.slice(id.lastIndexOf('/') + 1).replace(/[-_](\d{4}|\d{8}|\d{4}-\d{2}-\d{2})$/, '');
    const words = slug.split(/[-_]/).filter(Boolean).map((w) => {
        const lower = w.toLowerCase();
        if (BRANDS[lower]) return BRANDS[lower]!;
        if (/^v\d/i.test(w)) return w.toUpperCase();
        return w.charAt(0).toUpperCase() + w.slice(1);
    });
    return words.join(' ') || id;
}
