'use client';

import { useEffect, useMemo, useState } from 'react';
import { Monitor, RefreshCw, Square } from '../../../../components/glyphs';
import { previewDocument, type PreviewScene } from './previewDocument';
import type { WidgetDesign } from '@repo/widget-core/config';

interface Props {
    design: WidgetDesign;
    agentId: string;
    agentName: string;
    apiBase: string;
}

const REMOUNT_DEBOUNCE_MS = 260;

function SceneButton({ active, onClick, icon: Icon, label }: {
    active: boolean; onClick: () => void; icon: typeof Monitor; label: string;
}) {
    return (
        <button
            onClick={onClick}
            className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border flex items-center gap-1.5 transition-colors ${active
                ? 'bg-surface-hover text-foreground border-subtle'
                : 'bg-surface text-muted border-ghost hover:text-foreground'}`}
        >
            <Icon size={12} strokeWidth={1.8} />
            {label}
        </button>
    );
}

// allow-same-origin lets the widget use localStorage; forms, popups and navigation stay blocked.
export default function WidgetPreview({ design, agentId, agentName, apiBase }: Props) {
    const [scene, setScene] = useState<PreviewScene>('storefront');
    const [settled, setSettled] = useState(design);
    const [nonce, setNonce] = useState(0);

    useEffect(() => {
        const timer = setTimeout(() => setSettled(design), REMOUNT_DEBOUNCE_MS);
        return () => clearTimeout(timer);
    }, [design]);

    // Memoised: any srcdoc change reloads the iframe and would drop an answer in progress.
    const doc = useMemo(
        () => previewDocument(settled, { agentId, agentName, apiBase, scene, cacheToken: nonce }),
        [settled, agentId, agentName, apiBase, scene, nonce],
    );

    return (
        <div className="flex flex-col">
            <div className="flex items-center justify-between px-3 py-2 border-b border-ghost shrink-0">
                <div className="flex items-center gap-1.5">
                    <SceneButton active={scene === 'storefront'} onClick={() => setScene('storefront')}
                        icon={Monitor} label="Storefront" />
                    <SceneButton active={scene === 'blank'} onClick={() => setScene('blank')}
                        icon={Square} label="Blank page" />
                </div>
                <button
                    onClick={() => setNonce((n) => n + 1)}
                    className="text-[11px] text-muted hover:text-foreground flex items-center gap-1.5"
                    title="Remount the widget from scratch"
                >
                    <RefreshCw size={12} strokeWidth={1.8} />
                    Remount
                </button>
            </div>

            <iframe
                key={`${nonce}-${scene}-${JSON.stringify(settled)}`}
                title="Widget preview"
                srcDoc={doc}
                sandbox="allow-scripts allow-same-origin"
                className="w-full bg-white h-[max(560px,calc(100dvh-12rem))]"
            />
        </div>
    );
}
