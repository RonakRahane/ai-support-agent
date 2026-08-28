'use client';

import { AlertTriangle, RefreshCw } from '../../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { toneSurface } from '@repo/ui/tone';
import type { ShopifyConnection } from '../../../../../lib/api';

export function ReconnectBanner({
    connection,
    disabled,
    onReconnect,
}: {
    connection: ShopifyConnection;
    disabled: boolean;
    onReconnect: (connection: ShopifyConnection) => void;
}) {
    return (
        <div
            className={`mt-3 flex flex-col gap-2 rounded-lg border p-3 text-xs sm:flex-row sm:items-center sm:justify-between ${toneSurface.danger}`}
        >
            <div className="flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
                <p>
                    {connection.last_error ??
                        'This store stopped responding and needs to be reconnected.'}
                </p>
            </div>
            <Button
                size="sm"
                disabled={disabled}
                onClick={() => onReconnect(connection)}
                icon={<RefreshCw className="w-3.5 h-3.5" />}
                title={`Reconnect ${connection.shop_domain}`}
            >
                Reconnect
            </Button>
        </div>
    );
}
