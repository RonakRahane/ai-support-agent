'use client';

// Every plan sees it, but only plans with fixing can apply it, after a confirmation.

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';

import {
    keepLabel, raiseLabel, raiseNote, raiseTitle, raisedLine, thresholdLine,
} from '../../../../features/improvement/threshold';
import type { ThresholdState } from '../../../../features/improvement/useThreshold';

const FRAME = 'border-t border-ghost px-6 py-4';

export function ThresholdNotice({ state }: { state: ThresholdState }) {
    const [confirming, setConfirming] = useState(false);
    const { suggestion, applied } = state;

    if (!suggestion) {
        return applied ? <p className={`${FRAME} text-[13px] text-foreground`}>{raisedLine(applied)}</p> : null;
    }
    return (
        <div className={FRAME}>
            <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
                <p className="min-w-0 max-w-2xl text-[13px] text-foreground">{thresholdLine(suggestion)}</p>
                {state.enabled && (
                    <Button size="sm" loading={state.applying} onClick={() => setConfirming(true)}>
                        {raiseLabel(suggestion)}
                    </Button>
                )}
            </div>
            {state.error && <p role="alert" className="mt-2 text-[12px] text-danger">{state.error}</p>}
            <Dialog open={confirming} onClose={() => setConfirming(false)} title={raiseTitle(suggestion)}>
                <p>{raiseNote(suggestion)}</p>
                <DialogActions>
                    <Button variant="ghost" className="border border-ghost" onClick={() => setConfirming(false)}>
                        {keepLabel(suggestion)}
                    </Button>
                    <Button variant="primary" onClick={() => { setConfirming(false); state.apply(); }}>
                        {raiseLabel(suggestion)}
                    </Button>
                </DialogActions>
            </Dialog>
        </div>
    );
}
