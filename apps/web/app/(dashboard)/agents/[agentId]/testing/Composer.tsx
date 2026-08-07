'use client';

import { CornerDownLeft } from '../../../../components/glyphs';

export function Composer({
    value,
    onChange,
    onSend,
    onStop,
    busy,
    disabled,
    showSuggestions,
    suggestions,
    placeholder,
}: {
    value: string;
    onChange: (value: string) => void;
    onSend: (text: string) => void;
    onStop: () => void;
    busy: boolean;
    disabled: boolean;
    showSuggestions: boolean;
    suggestions: string[];
    placeholder: string;
}) {
    return (
        <div className="shrink-0 border-t bg-card">
            {showSuggestions && suggestions.length > 0 && (
                <div className="flex items-center gap-2 overflow-x-auto px-4 pt-3 hide-scrollbar">
                    {suggestions.map((q) => (
                        <button
                            key={q}
                            type="button"
                            onClick={() => onSend(q)}
                            className="h-8 shrink-0 rounded-[16px] border bg-card px-3.5 text-[12px] text-muted transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                        >
                            {q}
                        </button>
                    ))}
                </div>
            )}

            <div className="flex h-14 items-center gap-3 px-4">
                {/* A raw input: the shared one's border, background and radius would all need undoing. */}
                <input
                    type="text"
                    aria-label="Ask this agent a question"
                    placeholder={placeholder}
                    value={value}
                    onChange={(e) => onChange(e.target.value)}
                    onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                            e.preventDefault();
                            onSend(value);
                        }
                    }}
                    className="h-full w-full flex-1 border-none bg-transparent text-[14px] text-foreground placeholder:text-muted focus:outline-none focus:ring-0"
                    disabled={disabled}
                />
                {busy ? (
                    <button
                        type="button"
                        onClick={onStop}
                        aria-label="Stop the reply"
                        className="inline-flex h-8 shrink-0 items-center gap-2 rounded-lg bg-button px-3 text-[12px] font-medium text-button-text transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                    >
                        Stop
                        <span aria-hidden="true" className="h-2.5 w-2.5 rounded-[2px] bg-current" />
                    </button>
                ) : (
                    <button
                        type="button"
                        onClick={() => onSend(value)}
                        disabled={!value.trim() || disabled}
                        className="inline-flex h-8 shrink-0 items-center gap-2 rounded-lg bg-button px-3 text-[12px] font-medium text-button-text transition-opacity hover:opacity-90 disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                    >
                        Send
                        <CornerDownLeft size={12} strokeWidth={2} />
                    </button>
                )}
            </div>
        </div>
    );
}
