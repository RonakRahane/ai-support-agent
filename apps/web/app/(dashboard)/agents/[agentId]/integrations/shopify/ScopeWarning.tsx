// Shopify never adds permissions in place, so the fix is always a reconnect.

import { ShieldAlert } from '../../../../../components/glyphs';
import { toneSurface } from '@repo/ui/tone';
import type { ShopifyScopeGap } from '../../../../../lib/api';
import { scopeGapLine } from '../../../../../features/integrations/shopify';

export function ScopeWarning({ gaps }: { gaps: ShopifyScopeGap[] }) {
    if (gaps.length === 0) return null;

    return (
        <div className={`mt-3 rounded-lg border p-3 text-xs ${toneSurface.warning}`}>
            <div className="flex items-center gap-2 mb-1.5 font-medium">
                <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
                <span>
                    {gaps.length === 1
                        ? 'One permission is missing'
                        : `${gaps.length} permissions are missing`}
                </span>
            </div>
            <ul className="space-y-1">
                {gaps.map((gap) => (
                    <li key={gap.scope}>{scopeGapLine(gap.scope, gap.tools)}</li>
                ))}
            </ul>
            <p className="mt-2">
                Reconnect the store to grant them.
            </p>
        </div>
    );
}
