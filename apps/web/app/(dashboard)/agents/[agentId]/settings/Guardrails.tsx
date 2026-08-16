'use client';

import { ShieldCheck } from '../../../../components/glyphs';

import {
    GUARDRAIL_CATEGORIES, summarise, toggle,
    type GuardrailSettings,
} from '../../../../features/agents/guardrails';

export function Guardrails({ settings, onChange }: {
    settings: GuardrailSettings;
    onChange: (next: GuardrailSettings) => void;
}) {
    return (
        <section className="border-t border-ghost pt-5 mt-1 space-y-3">
            <div>
                <h3 className="text-[13px] font-medium text-foreground inline-flex items-center gap-1.5">
                    <ShieldCheck size={13} className="text-muted shrink-0" />
                    Guardrails
                </h3>
                <p className="text-[12px] text-muted mt-1 max-w-2xl">
                    {summarise(settings)}. The AI reads each customer message for what it means,
                    so reworded messages are caught too; answers are checked by keyword. A blocked
                    answer is handed to you instead of being sent.
                </p>
            </div>

            <div className="grid grid-cols-[1fr_auto_auto] gap-x-3 sm:gap-x-4 gap-y-2 items-center">
                <span className="text-[11px] text-muted uppercase tracking-wider">Category</span>
                <span className="text-[11px] text-muted uppercase tracking-wider text-center w-[72px] sm:w-24">In answers</span>
                <span className="text-[11px] text-muted uppercase tracking-wider text-center w-[72px] sm:w-24">From customers</span>

                {GUARDRAIL_CATEGORIES.map((category) => {
                    const setting = settings[category.key] ?? { outbound: true, inbound: false };
                    return (
                        <Row
                            key={category.key}
                            label={category.label}
                            outboundHint={category.outbound}
                            inboundHint={category.inbound}
                            outbound={setting.outbound}
                            inbound={setting.inbound}
                            onToggle={(direction) => onChange(toggle(settings, category.key, direction))}
                        />
                    );
                })}
            </div>
        </section>
    );
}

function Row({ label, outboundHint, inboundHint, outbound, inbound, onToggle }: {
    label: string; outboundHint: string; inboundHint: string;
    outbound: boolean; inbound: boolean;
    onToggle: (direction: 'outbound' | 'inbound') => void;
}) {
    return (
        <>
            <div className="py-1.5">
                <p className="text-[13px] text-foreground">{label}</p>
                <p className="text-[11px] text-muted mt-0.5">{outbound ? outboundHint : inboundHint}</p>
            </div>
            <Switch on={outbound} label={`Block ${label.toLowerCase()} in answers`} onToggle={() => onToggle('outbound')} />
            <Switch on={inbound} label={`Refuse ${label.toLowerCase()} from customers`} onToggle={() => onToggle('inbound')} />
        </>
    );
}

function Switch({ on, label, onToggle }: { on: boolean; label: string; onToggle: () => void }) {
    return (
        <div className="w-[72px] sm:w-24 flex justify-center">
            <button
                type="button"
                role="switch"
                aria-checked={on}
                aria-label={label}
                onClick={onToggle}
                className={`w-9 h-5 rounded-full transition-colors relative ${
                    on ? 'bg-button' : 'bg-surface-hover border border-ghost'
                }`}
            >
                <span
                    className={`absolute top-0.5 w-4 h-4 rounded-full bg-surface shadow-sm transition-all ${
                        on ? 'left-[18px]' : 'left-0.5'
                    }`}
                />
            </button>
        </div>
    );
}
