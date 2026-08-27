'use client';

// No write happens until the saved design has loaded.

import { useCallback, useEffect, useRef, useState } from 'react';
import { DESIGN_DEFAULTS, readDesign, sameDesign, type WidgetDesign } from '@repo/widget-core/config';
import {
    errorMessage,
    type ApiClient, type WidgetConfigState, type WidgetVersion,
} from '../../../../lib/api';
import { canAutosaveDesign, canWriteDesign } from './designRules';
import { useApi } from '../../../../lib/useApi';

export type SaveStatus = 'loading' | 'ready' | 'saving' | 'error';

const AUTOSAVE_MS = 900;

const EMPTY: WidgetConfigState = {
    published: DESIGN_DEFAULTS,
    draft: DESIGN_DEFAULTS,
    is_dirty: false,
    is_live: false,
    published_version: 0,
    published_at: null,
    versions: [],
};

type Call = (api: ApiClient, agentId: string) => Promise<WidgetConfigState>;

function useRemote(agentId: string | null) {
    const api = useApi();

    const [state, setState] = useState<WidgetConfigState>(EMPTY);
    const [status, setStatus] = useState<SaveStatus>('loading');
    const [error, setError] = useState<string | null>(null);
    const [loaded, setLoaded] = useState(false);

    const run = useCallback(async (call: Call): Promise<WidgetConfigState | null> => {
        // Every write goes through here and waits for the load, so defaults never overwrite the saved design.
        if (!agentId || !canWriteDesign(loaded, status)) return null;
        setStatus('saving');
        try {
            const next = await call(api, agentId);
            setState(next);
            setError(null);
            setStatus('ready');
            return next;
        } catch (err) {
            setError(errorMessage(err));
            setStatus('error');
            return null;
        }
    }, [api, agentId, loaded, status]);

    return { api, state, setState, status, setStatus, error, setError, run, loaded, setLoaded };
}

function useAutosave(draft: WidgetDesign, enabled: boolean, save: (design: WidgetDesign) => void) {
    useEffect(() => {
        if (!enabled) return;
        const timer = setTimeout(() => save(draft), AUTOSAVE_MS);
        return () => clearTimeout(timer);
        // save changes every render; listing it would keep resetting the timer so it never fires.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [draft, enabled]);
}

export function useWidgetConfig(agentId: string | null) {
    const { api, state, setState, status, setStatus, error, setError, run, loaded, setLoaded } = useRemote(agentId);
    const [draft, setDraft] = useState<WidgetDesign>(DESIGN_DEFAULTS);

    const savedDraft = useRef<WidgetDesign>(DESIGN_DEFAULTS);

    const adopt = useCallback((next: WidgetConfigState) => {
        // Always via readDesign: a missing field would flip its input from uncontrolled to controlled.
        const design = readDesign(next.draft);
        setState({ ...next, draft: design, published: readDesign(next.published) });
        setDraft(design);
        savedDraft.current = design;
        setError(null);
        setStatus('ready');
        setLoaded(true);
    }, [setState, setError, setStatus, setLoaded]);

    useEffect(() => {
        if (!agentId) return;
        let cancelled = false;
        setLoaded(false);
        setStatus('loading');
        api.getWidgetConfig(agentId)
            .then((next) => { if (!cancelled) adopt(next); })
            .catch((err) => {
                if (cancelled) return;
                setError(errorMessage(err));
                setStatus('error');
            });
        return () => { cancelled = true; };
    }, [api, agentId, adopt, setError, setStatus, setLoaded]);

    useAutosave(
        draft,
        !!agentId && canAutosaveDesign(loaded, status, !sameDesign(draft, savedDraft.current)),
        (pending) => {
            void run((client, id) => client.saveWidgetDraft(id, pending)).then((next) => {
                if (next) savedDraft.current = next.draft;
            });
        },
    );

    const publish = useCallback(async () => {
        const saved = await run((client, id) => client.saveWidgetDraft(id, draft));
        if (!saved) return;
        savedDraft.current = saved.draft;
        const next = await run((client, id) => client.publishWidgetConfig(id));
        if (next) adopt(next);
    }, [run, draft, adopt]);

    return {
        draft,
        published: state.published,
        versions: state.versions as WidgetVersion[],
        isLive: state.is_live,
        status,
        error,
        loaded,
        isDirty: state.is_dirty || !sameDesign(draft, state.published),
        setField: useCallback(<K extends keyof WidgetDesign>(key: K, value: WidgetDesign[K]) => {
            setDraft((prev) => ({ ...prev, [key]: value }));
        }, []),
        publish,
        unpublish: useCallback(async () => {
            const next = await run((client, id) => client.unpublishWidgetConfig(id));
            if (next) {
                adopt(next);
            }
        }, [run, adopt]),
        revert: useCallback(() => {
            setDraft(state.published);
            void run((client, id) => client.saveWidgetDraft(id, state.published));
        }, [state.published, run]),
        rollback: useCallback(async (version: number) => {
            const next = await run((client, id) => client.rollbackWidgetConfig(id, version));
            if (next) adopt(next);
        }, [run, adopt]),
    };
}
