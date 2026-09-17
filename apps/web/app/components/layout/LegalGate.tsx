'use client';

// Catches every way in that the sign-up checkbox does not: Google or Apple, older accounts and a TERMS_VERSION bump.

import { useEffect, useState } from 'react';
import { useClerk, useUser } from '@clerk/nextjs';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { LegalConsent } from '../LegalConsent';
import {
    PENDING_ACCEPTANCE_KEY,
    acceptanceRecord,
    hasAcceptedCurrentTerms,
    type LegalAcceptance,
} from '../../lib/legal';

function pendingAcceptance(): LegalAcceptance | null {
    try {
        const raw = sessionStorage.getItem(PENDING_ACCEPTANCE_KEY);
        return raw ? (JSON.parse(raw) as LegalAcceptance) : null;
    } catch {
        return null;
    }
}

export function LegalGate() {
    const { isLoaded, user } = useUser();
    const clerk = useClerk();
    const [agreed, setAgreed] = useState(false);
    const [error, setError] = useState('');
    const [saving, setSaving] = useState(false);
    // True until a pending sign-up acceptance has been checked, so the screen never flashes.
    const [checkingPending, setCheckingPending] = useState(true);

    const accepted = Boolean(user && hasAcceptedCurrentTerms(user.unsafeMetadata));

    const save = async (record: LegalAcceptance) => {
        if (!user) return;
        await user.update({ unsafeMetadata: { ...user.unsafeMetadata, legal: record } });
    };

    // Ticked on the sign-up page before a Google or Apple redirect: store it without asking again.
    useEffect(() => {
        if (!isLoaded || !user || !checkingPending) return;
        const pending = accepted ? null : pendingAcceptance();
        if (!pending) {
            setCheckingPending(false);
            return;
        }
        void save(pending)
            .then(() => { try { sessionStorage.removeItem(PENDING_ACCEPTANCE_KEY); } catch { /* nothing to clear */ } })
            .catch(() => { /* the screen below asks instead */ })
            .finally(() => setCheckingPending(false));
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isLoaded, user, accepted, checkingPending]);

    if (!isLoaded || !user || accepted || checkingPending) return null;

    const accept = async () => {
        if (!agreed) {
            setError('Tick the box to continue.');
            return;
        }
        setSaving(true);
        setError('');
        try {
            await save(acceptanceRecord());
        } catch {
            setError('Your acceptance could not be saved. Check your connection and try again.');
        } finally {
            setSaving(false);
        }
    };

    return (
        // Not dismissible: the only ways out are accepting or signing out.
        <Dialog open onClose={() => {}} title="Before you continue">
            <div className="space-y-4">
                <p className="text-[13px] leading-relaxed text-muted">
                    To use Questo, please confirm that you agree to our Terms of Service and have read our Privacy Policy.
                </p>
                <LegalConsent
                    id="gate-consent"
                    checked={agreed}
                    onChange={(next) => { setAgreed(next); if (next) setError(''); }}
                    error={error}
                />
            </div>
            <DialogActions>
                <Button variant="ghost" onClick={() => void clerk.signOut({ redirectUrl: '/sign-in' })}>
                    Sign out
                </Button>
                <Button variant="primary" onClick={() => void accept()} loading={saving}>
                    Accept and continue
                </Button>
            </DialogActions>
        </Dialog>
    );
}
