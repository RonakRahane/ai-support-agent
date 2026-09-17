'use client';

// Links open in a new tab so a half-filled sign-up form is not lost.

import Link from 'next/link';
import { PRIVACY_PATH, TERMS_PATH } from '../lib/legal';

export function LegalConsent({
    id,
    checked,
    onChange,
    error,
}: {
    id: string;
    checked: boolean;
    onChange: (checked: boolean) => void;
    error?: string;
}) {
    return (
        <div>
            <label htmlFor={id} className="flex cursor-pointer items-start gap-2.5 text-[13px] leading-relaxed text-muted">
                <input
                    id={id}
                    type="checkbox"
                    checked={checked}
                    onChange={(e) => onChange(e.target.checked)}
                    aria-invalid={error ? true : undefined}
                    aria-describedby={error ? `${id}-error` : undefined}
                    className="mt-[3px] h-4 w-4 shrink-0 cursor-pointer rounded border-ghost accent-[var(--text-foreground)]"
                />
                <span>
                    I have read and accept the{' '}
                    <Link href={TERMS_PATH} target="_blank" rel="noopener" className="font-medium text-foreground underline underline-offset-2">
                        Terms of Service
                    </Link>{' '}
                    and the{' '}
                    <Link href={PRIVACY_PATH} target="_blank" rel="noopener" className="font-medium text-foreground underline underline-offset-2">
                        Privacy Policy
                    </Link>
                    .
                </span>
            </label>
            {error && (
                <p id={`${id}-error`} role="alert" className="mt-1.5 pl-[26px] text-[12px] text-danger">
                    {error}
                </p>
            )}
        </div>
    );
}
