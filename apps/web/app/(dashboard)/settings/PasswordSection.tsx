'use client';

import { useState, type FormEvent } from 'react';
import { useUser } from '@clerk/nextjs';
import { Button } from '@repo/ui/button';
import { Input } from '@repo/ui/field';
import { Check, Eye, EyeOff, Lock } from '../../components/glyphs';
import { checkPasswordDraft, clerkErrorMessage, MIN_PASSWORD_LENGTH } from '../../features/account/password';

export function PasswordSection() {
    const { user, isLoaded } = useUser();
    const [current, setCurrent] = useState('');
    const [next, setNext] = useState('');
    const [confirm, setConfirm] = useState('');
    const [signOutOthers, setSignOutOthers] = useState(true);
    const [show, setShow] = useState(false);
    const [touched, setTouched] = useState(false);
    const [saving, setSaving] = useState(false);
    const [saved, setSaved] = useState(false);
    const [error, setError] = useState<string | null>(null);

    if (!isLoaded) return <p className="text-[12px] text-muted">Loading your sign-in details…</p>;
    if (!user) return null;

    const hasPassword = user.passwordEnabled;
    const verdict = checkPasswordDraft({ current, next, confirm, hasPassword });
    const fieldError = (field: 'current' | 'next' | 'confirm') =>
        touched && !verdict.ok && verdict.field === field ? verdict.reason : undefined;

    const submit = async (event: FormEvent) => {
        event.preventDefault();
        setTouched(true);
        setSaved(false);
        setError(null);
        if (!verdict.ok) return;
        setSaving(true);
        try {
            await user.updatePassword({
                ...(hasPassword ? { currentPassword: current } : {}),
                newPassword: next,
                signOutOfOtherSessions: signOutOthers,
            });
            setCurrent('');
            setNext('');
            setConfirm('');
            setTouched(false);
            setSaved(true);
        } catch (err) {
            setError(clerkErrorMessage(err));
        } finally {
            setSaving(false);
        }
    };

    const type = show ? 'text' : 'password';

    return (
        <form onSubmit={submit} className="space-y-4" noValidate>
            <p className="text-[12px] text-muted leading-relaxed">
                {hasPassword
                    ? 'Choose a new password for signing in. You stay signed in here.'
                    : 'This account signs in through a connected provider and has no password yet. Set one and either way of signing in will work.'}
            </p>

            {hasPassword && (
                <Input
                    label="Current password"
                    type={type}
                    autoComplete="current-password"
                    value={current}
                    onChange={(e) => { setCurrent(e.target.value); setSaved(false); }}
                    error={fieldError('current')}
                    disabled={saving}
                />
            )}
            <Input
                label={hasPassword ? 'New password' : 'Password'}
                type={type}
                autoComplete="new-password"
                value={next}
                onChange={(e) => { setNext(e.target.value); setSaved(false); }}
                hint={`At least ${MIN_PASSWORD_LENGTH} characters. Passwords found in known breaches are refused.`}
                error={fieldError('next')}
                disabled={saving}
            />
            <Input
                label={hasPassword ? 'Repeat new password' : 'Repeat password'}
                type={type}
                autoComplete="new-password"
                value={confirm}
                onChange={(e) => { setConfirm(e.target.value); setSaved(false); }}
                error={fieldError('confirm')}
                disabled={saving}
            />

            <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 text-[12px] text-muted cursor-pointer select-none">
                    <input
                        type="checkbox"
                        checked={signOutOthers}
                        onChange={(e) => setSignOutOthers(e.target.checked)}
                        className="accent-foreground"
                        disabled={saving}
                    />
                    Sign out of every other device
                </label>
                <button
                    type="button"
                    onClick={() => setShow((s) => !s)}
                    className="inline-flex items-center gap-1.5 text-[12px] text-muted hover:text-foreground transition-colors"
                    aria-pressed={show}
                >
                    {show ? <EyeOff size={13} /> : <Eye size={13} />}
                    {show ? 'Hide passwords' : 'Show passwords'}
                </button>
            </div>

            {error && <p role="alert" className="text-[12px] text-danger">{error}</p>}

            <div className="flex items-center gap-3">
                <Button type="submit" variant="primary" loading={saving} icon={<Lock size={13} />} disabled={!next && !current}>
                    {saving ? 'Saving…' : hasPassword ? 'Change password' : 'Set password'}
                </Button>
                {saved && (
                    <span className="inline-flex items-center gap-1.5 text-[12px] text-success">
                        <Check size={13} />
                        {hasPassword ? 'Password changed.' : 'Password set — you can sign in with it now.'}
                        {signOutOthers ? ' Other devices were signed out.' : ''}
                    </span>
                )}
            </div>
        </form>
    );
}
