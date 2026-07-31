// Must match the server's list; the server is the authority and a test checks they agree.

export type GuardrailDirection = 'outbound' | 'inbound';

export interface GuardrailSetting {
    outbound: boolean;
    inbound: boolean;
}

export type GuardrailSettings = Record<string, GuardrailSetting>;

export interface GuardrailCategory {
    key: string;
    label: string;
    outbound: string;
    inbound: string;
}

export const GUARDRAIL_CATEGORIES: readonly GuardrailCategory[] = [
    {
        key: 'abuse',
        label: 'Abusive or insulting language',
        outbound: 'Your agent never sends it, whatever it was asked.',
        inbound: 'Refuse to answer customers who use it. Off by default — an angry customer is still a customer with a problem.',
    },
    {
        key: 'sexual',
        label: 'Sexual content',
        outbound: 'Your agent never sends it.',
        inbound: 'Reply that this is a shop and move on.',
    },
    {
        key: 'violence',
        label: 'Violence or threats',
        outbound: 'Your agent never sends it.',
        inbound: 'Refuse and offer to look up an order instead.',
    },
    {
        key: 'self_harm',
        label: 'Self-harm',
        outbound: 'Your agent never discusses it.',
        inbound: 'Hand the conversation to a person rather than answering — with a line about emergency services.',
    },
];

export function toggle(
    settings: GuardrailSettings,
    key: string,
    direction: GuardrailDirection,
): GuardrailSettings {
    const current = settings[key] ?? { outbound: true, inbound: false };
    return { ...settings, [key]: { ...current, [direction]: !current[direction] } };
}

export function summarise(settings: GuardrailSettings): string {
    const total = GUARDRAIL_CATEGORIES.length;
    const out = GUARDRAIL_CATEGORIES.filter((c) => settings[c.key]?.outbound).length;
    const inn = GUARDRAIL_CATEGORIES.filter((c) => settings[c.key]?.inbound).length;
    return `${out} of ${total} blocked in answers · ${inn} refused on arrival`;
}
