// The minimum length is Clerk's default; Clerk's own policy can be stricter and still applies.

export const MIN_PASSWORD_LENGTH = 8;

export interface PasswordDraft {
    current: string;
    next: string;
    confirm: string;
    hasPassword: boolean;
}

export type PasswordVerdict = { ok: true } | { ok: false; field: 'current' | 'next' | 'confirm'; reason: string };

export function checkPasswordDraft(draft: PasswordDraft): PasswordVerdict {
    if (draft.hasPassword && !draft.current) {
        return { ok: false, field: 'current', reason: 'Enter your current password first.' };
    }
    if (draft.next.length < MIN_PASSWORD_LENGTH) {
        return { ok: false, field: 'next', reason: `At least ${MIN_PASSWORD_LENGTH} characters.` };
    }
    if (draft.hasPassword && draft.next === draft.current) {
        return { ok: false, field: 'next', reason: 'That is your current password.' };
    }
    if (draft.confirm !== draft.next) {
        return { ok: false, field: 'confirm', reason: 'The two passwords do not match.' };
    }
    return { ok: true };
}

// Clerk errors carry longMessage for people; message is only a short label.
export function clerkErrorMessage(err: unknown): string {
    const errors = (err as { errors?: { code?: string; message?: string; longMessage?: string }[] } | null)?.errors;
    const first = Array.isArray(errors) ? errors[0] : undefined;
    if (first) {
        if (first.code === 'form_password_validation_failed') return 'Your current password is not right.';
        return first.longMessage || first.message || 'The password could not be changed.';
    }
    return err instanceof Error && err.message ? err.message : 'The password could not be changed.';
}
