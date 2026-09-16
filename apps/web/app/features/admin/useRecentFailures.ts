'use client';

// Each change re-reads in the background and only the newest read is shown.

import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, errorMessage, type PlatformFailures } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { createLatestGuard } from '../testing/latest';
import { FAILED_JOBS_SHOWN, clearedSummary, withoutJob, withoutJobs } from './failures';

function useFailuresRead() {
    const api = useApi();
    const [data, setData] = useState<PlatformFailures | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const guard = useRef(createLatestGuard()).current;

    const load = useCallback(async ({ fresh = false, background = false } = {}) => {
        const current = guard.begin();
        if (!background) {
            setLoading(true);
            setError(null);
        }
        try {
            const next = await api.getPlatformFailures(FAILED_JOBS_SHOWN, { fresh });
            if (current()) setData(next);
        } catch (err) {
            if (current() && !background) setError(errorMessage(err));
        } finally {
            if (!background) setLoading(false);
        }
    }, [api, guard]);

    useEffect(() => { void load(); }, [load]);

    // Drop reads in flight, so one started before the delete cannot bring the row back.
    const settle = useCallback((change: (data: PlatformFailures) => PlatformFailures) => {
        guard.abandon();
        setData((current) => current && change(current));
        void load({ fresh: true, background: true });
    }, [guard, load]);

    return { api, data, error, loading, load, settle };
}

export function useRecentFailures() {
    const { api, data, error, loading, load, settle } = useFailuresRead();
    const [deleting, setDeleting] = useState<string | null>(null);
    const [clearing, setClearing] = useState(false);
    const [rowError, setRowError] = useState<{ jobId: string; message: string } | null>(null);
    const [clearError, setClearError] = useState<string | null>(null);
    const [notice, setNotice] = useState<string | null>(null);

    const remove = useCallback(async (jobId: string) => {
        setDeleting(jobId);
        setRowError(null);
        setNotice(null);
        try {
            await api.deleteFailedJob(jobId);
            settle((current) => withoutJob(current, jobId));
        } catch (err) {
            // A 404 means the job is already gone; treat it as deleted.
            if (err instanceof ApiError && err.isNotFound) settle((current) => withoutJob(current, jobId));
            else setRowError({ jobId, message: `Could not delete this job. ${errorMessage(err)}` });
        } finally {
            setDeleting(null);
        }
    }, [api, settle]);

    const clearAll = useCallback(async (): Promise<boolean> => {
        setClearing(true);
        setClearError(null);
        setRowError(null);
        setNotice(null);
        try {
            const { removed } = await api.clearFailedJobs();
            settle(withoutJobs);
            setNotice(clearedSummary(removed));
            return true;
        } catch (err) {
            setClearError(`Could not clear the list. ${errorMessage(err)}`);
            return false;
        } finally {
            setClearing(false);
        }
    }, [api, settle]);

    return {
        data, error, loading, deleting, clearing, rowError, clearError, notice,
        busy: deleting !== null || clearing,
        refresh: () => { void load({ fresh: true }); },
        remove, clearAll,
        dismissClearError: () => setClearError(null),
    };
}
