'use client';

// The Active tab only changes which tab is selected; only the search text filters the list.

import { LayoutGrid, List as ListIcon, Search } from '../../components/glyphs';
import { Input } from '@repo/ui/field';
import { IconButton } from '@repo/ui/icon-button';

export type StatusTab = 'all' | 'active' | 'drafts';
export type ViewMode = 'grid' | 'list';

export function AgentsToolbar({
    total,
    query,
    onQuery,
    tab,
    onTab,
    view,
    onView,
}: {
    total: number | null;
    query: string;
    onQuery: (value: string) => void;
    tab: StatusTab;
    onTab: (tab: StatusTab) => void;
    view: ViewMode;
    onView: (view: ViewMode) => void;
}) {
    const tabClass = (active: boolean) =>
        `px-3 py-1 rounded-lg font-medium transition-colors ${
            active ? 'bg-surface text-foreground font-semibold shadow-xs' : 'text-muted hover:text-foreground'
        }`;
    const viewClass = (active: boolean) =>
        `p-1.5 rounded-lg transition-colors ${
            active ? 'bg-surface text-foreground shadow-xs' : 'text-muted hover:text-foreground'
        }`;

    return (
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2">
            <div className="relative flex-1 max-w-md">
                <Search size={14} className="absolute left-2.5 sm:left-3 top-1/2 z-10 -translate-y-1/2 text-muted pointer-events-none" />
                <Input
                    type="text"
                    aria-label="Filter agents"
                    placeholder="Filter agents by name, model..."
                    value={query}
                    onChange={(e) => onQuery(e.target.value)}
                    inputClassName="pl-8 sm:pl-9"
                />
            </div>

            <div className="flex items-center gap-2">
                <div className="flex items-center bg-surface-hover border border-ghost rounded-xl p-1 text-xs">
                    <button onClick={() => onTab('all')} className={tabClass(tab === 'all')}>
                        {total === null ? 'All' : `All (${total})`}
                    </button>
                    <button onClick={() => onTab('active')} className={tabClass(tab === 'active')}>
                        Active
                    </button>
                </div>

                <div className="flex items-center bg-surface-hover border border-ghost rounded-xl p-1 text-xs">
                    <IconButton
                        onClick={() => onView('grid')}
                        aria-pressed={view === 'grid'}
                        className={viewClass(view === 'grid')}
                        label="Show agents as cards"
                        icon={<LayoutGrid size={15} />}
                    />
                    <IconButton
                        onClick={() => onView('list')}
                        aria-pressed={view === 'list'}
                        className={viewClass(view === 'list')}
                        label="Show agents as a list"
                        icon={<ListIcon size={15} />}
                    />
                </div>
            </div>
        </div>
    );
}
