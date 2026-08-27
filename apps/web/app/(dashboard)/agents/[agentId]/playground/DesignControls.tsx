'use client';

import {
    DESIGN_LIMITS, LAUNCHER_ICONS, LAUNCHER_STYLES,
    type PanelSurface, type WidgetDesign, type WidgetTheme,
} from '@repo/widget-core/config';
import { AnswerDetails, PrivacyLink, Suggestions } from './ContentControls';
import { Field, Toggle, type Setter } from './designFields';

// Options come from widget-core; an unknown launcher style would silently render as the plain gradient.
const LABELS: Record<string, string> = {
    'liquid-glass': 'Liquid glass',
    blob: 'Blob orb',
};

const titleCase = (value: string) => value.charAt(0).toUpperCase() + value.slice(1);
const options = (values: readonly string[]) =>
    values.map((value) => ({ value, label: LABELS[value] ?? titleCase(value) }));

const STYLES = options(LAUNCHER_STYLES);
const ICONS = options(LAUNCHER_ICONS);

type Option<V extends string> = { value: V; label: string };

const THEMES: readonly Option<WidgetTheme>[] = [{ value: 'light', label: 'Light' }, { value: 'dark', label: 'Dark' }];
const SURFACES: readonly Option<PanelSurface>[] = [{ value: 'solid', label: 'Solid' }, { value: 'glass', label: 'Liquid glass' }];

function Chips<V extends string>({ options, value, onSelect }: {
    options: readonly Option<V>[]; value: V; onSelect: (v: V) => void;
}) {
    return (
        <div className="flex flex-wrap gap-1.5">
            {options.map((option) => (
                <button
                    key={option.value}
                    onClick={() => onSelect(option.value)}
                    className={`px-2.5 py-1.5 rounded-xl text-[11px] border transition-colors font-medium ${value === option.value
                        ? 'bg-surface-hover text-foreground border-subtle'
                        : 'bg-surface text-muted border-ghost hover:text-foreground hover:border-subtle'}`}
                >
                    {option.label}
                </button>
            ))}
        </div>
    );
}

function ChoiceField<V extends string>({ label, options, value, onSelect, note }: {
    label: string; options: readonly Option<V>[]; value: V; onSelect: (v: V) => void; note?: string;
}) {
    return (
        <Field label={label}>
            <Chips options={options} value={value} onSelect={onSelect} />
            {note ? <p className="text-[11px] text-muted mt-1.5 leading-relaxed">{note}</p> : null}
        </Field>
    );
}

function ColorField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
    return (
        <Field label={label}>
            <div className="flex items-center gap-2">
                <input type="color" value={value} onChange={(e) => onChange(e.target.value)}
                    className="w-7 h-7 rounded cursor-pointer border-0 p-0 bg-transparent" aria-label={label} />
                <input type="text" value={value} onChange={(e) => onChange(e.target.value)}
                    aria-label={`${label} colour, hex value`}
                    className="w-24 text-[11px] border border-ghost rounded px-2 py-1.5 bg-card text-foreground font-mono uppercase focus:outline-none focus:border-subtle" />
            </div>
        </Field>
    );
}

function BubbleControls({ design, set }: { design: WidgetDesign; set: Setter }) {
    return (
        <>
            <Field label="Icon">
                <Chips options={ICONS} value={design.icon} onSelect={(v) => set('icon', v)} />
            </Field>

            <ColorField label="Icon colour" value={design.iconColor} onChange={(v) => set('iconColor', v)} />

            <Field label="Size" hint={`${design.size}px`}>
                <input type="range" min={DESIGN_LIMITS.size.min} max={DESIGN_LIMITS.size.max} step={2}
                    value={design.size} onChange={(e) => set('size', Number(e.target.value))}
                    className="w-full accent-stone-900" aria-label="Launcher size" />
            </Field>

            <div className="space-y-2">
                <Toggle label="Drop shadow" on={design.shadow} onToggle={() => set('shadow', !design.shadow)} />
                <Toggle label="Pulsing rings" on={design.rings} onToggle={() => set('rings', !design.rings)} />
            </div>
        </>
    );
}

function AppearanceControls({ design, set, isBubble }: { design: WidgetDesign; set: Setter; isBubble: boolean }) {
    return (
        <>
            <ChoiceField
                label={isBubble ? 'Panel' : 'Conversation card'}
                options={THEMES}
                value={design.theme}
                onSelect={(v) => set('theme', v)}
                note="The two colours below make the accent; set both the same for a solid colour."
            />

            <ChoiceField
                label={isBubble ? 'Panel background' : 'Card background'}
                options={SURFACES}
                value={design.panelSurface}
                onSelect={(v) => set('panelSurface', v)}
                note="Liquid glass lets your page show through, blurred, in the light or dark above."
            />

            {isBubble ? null : (
                <ChoiceField
                    label="Search bar"
                    options={THEMES}
                    value={design.barTheme}
                    onSelect={(v) => set('barTheme', v)}
                    note="The bar, its questions and greeting, always solid. Set it apart from the card if you like: a white bar under a dark glass card, or the other way round."
                />
            )}
        </>
    );
}

export default function DesignControls({ design, set }: { design: WidgetDesign; set: Setter }) {
    const isBubble = design.layout === 'bubble';

    return (
        <div className="p-5 space-y-5">
            <Field label="Launcher">
                <Chips
                    options={[{ value: 'bubble', label: 'Bubble' }, { value: 'search-bar', label: 'Search bar' }]}
                    value={design.layout}
                    onSelect={(v) => set('layout', v === 'search-bar' ? 'search-bar' : 'bubble')}
                />
            </Field>

            <AppearanceControls design={design} set={set} isBubble={isBubble} />

            {isBubble ? (
                <Field label="Treatment">
                    <Chips options={STYLES} value={design.style} onSelect={(v) => set('style', v)} />
                </Field>
            ) : null}

            <div className="grid grid-cols-2 gap-3">
                <ColorField label="Primary" value={design.color1} onChange={(v) => set('color1', v)} />
                <ColorField label="Secondary" value={design.color2} onChange={(v) => set('color2', v)} />
            </div>

            <Field label="Corner">
                <Chips
                    options={[
                        { value: 'bottom-right', label: 'Bottom right' },
                        { value: 'bottom-left', label: 'Bottom left' },
                    ]}
                    value={design.position}
                    onSelect={(v) => set('position', v === 'bottom-left' ? 'bottom-left' : 'bottom-right')}
                />
                <p className="text-[11px] text-muted mt-1.5 leading-relaxed">
                    {isBubble
                        ? 'Pick the side your cookie banner or cart drawer does not use.'
                        : 'The search bar is centred, so only the offset applies.'}
                </p>
            </Field>

            <Field label="Edge offset" hint={`${design.offset}px`}>
                <input type="range" min={DESIGN_LIMITS.offset.min} max={DESIGN_LIMITS.offset.max} step={2}
                    value={design.offset} onChange={(e) => set('offset', Number(e.target.value))}
                    className="w-full accent-stone-900" aria-label="Distance from the page edge" />
            </Field>

            {isBubble ? <BubbleControls design={design} set={set} /> : (
                <>
                    <p className="text-[11px] text-muted leading-relaxed">
                        The search bar has no launcher circle, so icon, size, shadow and rings
                        do not apply. It takes its accent from the primary colour.
                    </p>
                    <Field label="Bar width" hint={`${design.barWidth}px`}>
                        <input
                            type="range"
                            min={DESIGN_LIMITS.barWidth.min}
                            max={DESIGN_LIMITS.barWidth.max}
                            step={10}
                            value={design.barWidth}
                            onChange={(e) => set('barWidth', Number(e.target.value))}
                            className="w-full accent-stone-900"
                            aria-label="How wide the search bar is"
                        />
                        <p className="text-[11px] text-muted mt-1.5 leading-relaxed">
                            Never wider than 90% of the screen. The preview is narrower than a
                            real page, so a wide bar can look clipped here.
                        </p>
                    </Field>
                    <div className="grid grid-cols-2 gap-3">
                        <Field label="Bar height" hint={`${design.barHeight}px`}>
                            <input type="range" min={DESIGN_LIMITS.barHeight.min} max={DESIGN_LIMITS.barHeight.max} step={2}
                                value={design.barHeight} onChange={(e) => set('barHeight', Number(e.target.value))}
                                className="w-full accent-stone-900" aria-label="How tall the search bar is" />
                        </Field>
                        <Field label="Card height" hint={`${design.panelHeight}px`}>
                            <input type="range" min={DESIGN_LIMITS.panelHeight.min} max={DESIGN_LIMITS.panelHeight.max} step={10}
                                value={design.panelHeight} onChange={(e) => set('panelHeight', Number(e.target.value))}
                                className="w-full accent-stone-900" aria-label="How tall the conversation card is" />
                        </Field>
                    </div>
                    <p className="text-[11px] text-muted -mt-2 leading-relaxed">
                        The card opens once a question is asked. It never takes more than 85% of the
                        visitor&apos;s window.
                    </p>
                </>
            )}

            <Field label="Greeting">
                <textarea value={design.greeting} rows={3} onChange={(e) => set('greeting', e.target.value)}
                    aria-label="Greeting the widget opens with"
                    className="w-full text-[12px] border border-ghost rounded-lg px-2.5 py-2 bg-card text-foreground resize-none focus:outline-none focus:border-subtle" />
                <p className="text-[11px] text-muted mt-1.5 leading-relaxed">
                    {isBubble
                        ? 'Shown in a bubble above the launcher for 3 seconds when a page loads, then as the first message in the panel.'
                        : 'Shown in a bubble above the bar for 3 seconds when a page loads, then the suggested questions take its place.'}
                    {' '}Leave it empty for no greeting.
                </p>
            </Field>

            <Suggestions design={design} set={set} isBubble={isBubble} />

            <AnswerDetails design={design} set={set} />

            <Field label="Input placeholder">
                <input type="text" value={design.placeholder} onChange={(e) => set('placeholder', e.target.value)}
                    aria-label="Placeholder text in the widget's message box"
                    className="w-full text-[12px] border border-ghost rounded-lg px-2.5 py-2 bg-card text-foreground focus:outline-none focus:border-subtle" />
            </Field>

            <PrivacyLink design={design} set={set} />
        </div>
    );
}
