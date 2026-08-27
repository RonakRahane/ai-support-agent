'use client';

import { useEffect, useState } from 'react';
import { DESIGN_LIMITS, URL_PATTERN, type WidgetDesign } from '@repo/widget-core/config';
import { Field, Toggle, type Setter } from './designFields';

export function Suggestions({ design, set, isBubble }: { design: WidgetDesign; set: Setter; isBubble: boolean }) {
    const slots = [0, 1, 2];
    const at = (i: number) => design.suggestions[i] ?? '';

    const write = (i: number, value: string) => {
        const next = slots.map((slot) => (slot === i ? value : at(slot)));
        set('suggestions', next.filter((entry) => entry.trim() !== ''));
    };

    return (
        <Field
            label="Suggested questions"
            hint={design.showSuggestions ? `${design.suggestions.length}/${DESIGN_LIMITS.suggestions}` : 'off'}
        >
            <div className="flex items-center justify-between mb-2">
                <span className="text-[12px] text-muted">
                    {design.showSuggestions
                        ? (isBubble ? 'Offered under the greeting when the panel opens.' : 'Offered above the bar once the greeting has shown.')
                        : (isBubble ? 'The panel opens with the greeting only.' : 'The bar opens to a plain input.')}
                </span>
                <Toggle label="Show suggested questions" on={design.showSuggestions} onToggle={() => set('showSuggestions', !design.showSuggestions)} />
            </div>
            <div className="space-y-2">
                {slots.map((i) => (
                    <input
                        key={i}
                        value={at(i)}
                        maxLength={DESIGN_LIMITS.suggestion}
                        onChange={(e) => write(i, e.target.value)}
                        placeholder={PLACEHOLDER_QUESTIONS[i]}
                        aria-label={`Suggested question ${i + 1}`}
                        disabled={!design.showSuggestions}
                        className="w-full text-[12px] border border-ghost rounded-lg px-2.5 py-2 bg-card text-foreground focus:outline-none focus:border-subtle disabled:opacity-50"
                    />
                ))}
            </div>
            <p className="text-[11px] text-muted mt-1.5 leading-relaxed">
                Use questions your knowledge base can answer. Blank boxes use the defaults.
            </p>
        </Field>
    );
}

export function AnswerDetails({ design, set }: { design: WidgetDesign; set: Setter }) {
    return (
        <Field label="Under each answer">
            <div className="space-y-2">
                <Toggle label="Show sources" on={design.showSources} onToggle={() => set('showSources', !design.showSources)} />
                <Toggle label="Show activity" on={design.showActivity} onToggle={() => set('showActivity', !design.showActivity)} />
            </div>
            <p className="text-[11px] text-muted mt-1.5 leading-relaxed">
                Sources are the help pages and store records an answer used; activity is what your agent checked, shown when it took more than one step.
            </p>
        </Field>
    );
}

// Only an empty box or a full http(s) address is saved, so autosave never sends a half-typed link.
export function PrivacyLink({ design, set }: { design: WidgetDesign; set: Setter }) {
    const [text, setText] = useState(design.privacyUrl);
    useEffect(() => setText(design.privacyUrl), [design.privacyUrl]);
    const value = text.trim();
    const valid = value === '' || (value.length <= DESIGN_LIMITS.privacyUrl && URL_PATTERN.test(value));

    return (
        <Field label="Privacy policy link">
            <input
                type="url"
                value={text}
                maxLength={DESIGN_LIMITS.privacyUrl}
                placeholder="https://yourstore.com/policies/privacy-policy"
                aria-label="Privacy policy link"
                aria-invalid={!valid}
                onChange={(e) => {
                    setText(e.target.value);
                    const next = e.target.value.trim();
                    if (next === '' || (next.length <= DESIGN_LIMITS.privacyUrl && URL_PATTERN.test(next))) set('privacyUrl', next);
                }}
                className="w-full text-[12px] border border-ghost rounded-lg px-2.5 py-2 bg-card text-foreground focus:outline-none focus:border-subtle"
            />
            <p className="text-[11px] text-muted mt-1.5 leading-relaxed">
                {valid
                    ? 'The panel tells visitors their chat is stored and links here. Leave it empty to show the note without a link.'
                    : 'Use the full address, starting with https://. Until then the note shows without a link.'}
            </p>
        </Field>
    );
}

const PLACEHOLDER_QUESTIONS = [
    'What is your return policy?',
    'How long does delivery take?',
    'Do you ship internationally?',
];
