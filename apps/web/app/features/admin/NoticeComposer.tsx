'use client';

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Megaphone, Trash2 } from '../../components/glyphs';

import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { IconButton } from '@repo/ui/icon-button';
import { Badge } from '@repo/ui/badge';
import { ErrorState } from '@repo/ui/error-state';
import { Select, Textarea } from '@repo/ui/field';
import { Loading } from '@repo/ui/spinner';
import { errorMessage, type AdminNotice, type NoticeLevel } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { localStamp } from '../../lib/time';

const LEVELS: { value: NoticeLevel; label: string }[] = [
    { value: 'info', label: 'Info — an ordinary announcement' },
    { value: 'warning', label: 'Warning — service is degraded' },
    { value: 'critical', label: 'Critical — cannot be dismissed by the reader' },
];

const MAX = 500;

const when = (iso: string | null) => localStamp(iso, '');

export function NoticeComposer() {
    const api = useApi();
    const [notices, setNotices] = useState<AdminNotice[] | null>(null);
    const [message, setMessage] = useState('');
    const [level, setLevel] = useState<NoticeLevel>('info');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [listError, setListError] = useState<string | null>(null);

    const load = useCallback(() => {
        setListError(null);
        api.listNotices()
            .then(setNotices)
            .catch((err) => setListError(errorMessage(err)));
    }, [api]);

    useEffect(load, [load]);

    const post = async () => {
        const text = message.trim();
        if (!text) return;
        setBusy(true);
        setError(null);
        try {
            await api.postNotice({ message: text, level });
            setMessage('');
            load();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    };

    const retire = async (id: string) => {
        setError(null);
        try {
            await api.retireNotice(id);
            load();
        } catch (err) {
            setError(errorMessage(err));
        }
    };

    const [pendingDelete, setPendingDelete] = useState<AdminNotice | null>(null);
    const [deleting, setDeleting] = useState(false);

    const remove = async () => {
        if (!pendingDelete) return;
        setDeleting(true);
        setError(null);
        try {
            await api.deleteNotice(pendingDelete.id);
            setPendingDelete(null);
            load();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setDeleting(false);
        }
    };

    // Same rule the merchant banner uses: active, started and not yet ended.
    const now = Date.now();
    const live = (notices ?? []).filter((n) => n.is_active
        && (!n.starts_at || Date.parse(n.starts_at) <= now)
        && (!n.ends_at || Date.parse(n.ends_at) > now));

    return (
        <div className="space-y-4">
            <Textarea
                label="Message to every merchant"
                hint={`Shown across the top of every page until it is retired. ${MAX - message.length} characters left.`}
                value={message}
                onChange={(e) => setMessage(e.target.value.slice(0, MAX))}
                rows={3}
                placeholder="Answers are slower than usual this morning — our model provider is degraded and we are watching it."
            />
            <Select
                label="Level"
                hint="Critical notices cannot be dismissed. Use them only when what merchants see cannot be trusted."
                value={level}
                onChange={(e) => setLevel(e.target.value as NoticeLevel)}
                options={LEVELS.map((l) => ({ value: l.value, label: l.label }))}
            />
            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} />}
            <div className="flex items-center gap-3">
                <Button
                    variant="primary"
                    onClick={() => void post()}
                    loading={busy}
                    disabled={!message.trim()}
                    icon={<Megaphone size={13} />}
                >
                    Post to every merchant
                </Button>
                {live.length > 0 && (
                    <span className="text-[11px] text-muted">
                        {live.length === 1 ? 'One notice is live' : `${live.length} notices are live`}
                        {' — '}the newest is the one shown.
                    </span>
                )}
            </div>

            {listError && (
                <ErrorState
                    icon={<AlertTriangle size={15} />}
                    message={`The posted notices could not be loaded: ${listError}`}
                    onRetry={load}
                />
            )}
            {notices === null ? (listError ? null : <Loading size={16} pad="py-6" className="text-xs" />) : (
                <ul className="border-t border-ghost">
                    {notices.length === 0 && (
                        <li className="py-3 text-[12px] text-muted">Nothing has been posted.</li>
                    )}
                    {notices.map((n) => (
                        <li key={n.id} className="flex flex-wrap items-start gap-3 border-b border-ghost py-3 last:border-0">
                            <Badge tone={n.level === 'critical' ? 'danger' : n.level === 'warning' ? 'warning' : 'neutral'}>
                                {n.level}
                            </Badge>
                            <div className="min-w-0 flex-1">
                                <p className={`text-[13px] ${n.is_active ? 'text-foreground' : 'text-muted line-through'}`}>
                                    {n.message}
                                </p>
                                <p className="mt-0.5 text-[11px] text-muted">
                                    {n.created_by} · {when(n.created_at)}
                                    {!n.is_active && ' · retired'}
                                </p>
                            </div>
                            <div className="flex shrink-0 items-center gap-1.5">
                                {n.is_active && (
                                    <Button size="sm" onClick={() => void retire(n.id)}>Retire</Button>
                                )}
                                <IconButton
                                    label="Delete this notice"
                                    icon={<Trash2 size={13} />}
                                    tone="danger"
                                    onClick={() => setPendingDelete(n)}
                                />
                            </div>
                        </li>
                    ))}
                </ul>
            )}

            <Dialog
                open={pendingDelete !== null}
                onClose={() => { if (!deleting) setPendingDelete(null); }}
                title="Delete this notice?"
            >
                <div className="space-y-3">
                    <p className="rounded-lg border border-ghost bg-surface px-3 py-2 text-foreground">
                        {pendingDelete?.message}
                    </p>
                    <p>
                        This removes it from the record for good. If it was a real announcement,
                        <strong className="font-medium text-foreground"> retire </strong>
                        it instead — that takes it off merchants&apos; screens and keeps what was said.
                    </p>
                    {error && <p className="text-danger" role="alert">{error}</p>}
                </div>
                <DialogActions>
                    <Button
                        variant="ghost"
                        onClick={() => setPendingDelete(null)}
                        disabled={deleting}
                        className="border border-ghost"
                    >
                        Keep it
                    </Button>
                    <Button variant="danger" onClick={() => void remove()} loading={deleting}>
                        Delete notice
                    </Button>
                </DialogActions>
            </Dialog>
        </div>
    );
}
