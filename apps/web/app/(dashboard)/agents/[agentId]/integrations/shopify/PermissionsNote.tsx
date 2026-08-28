// Every claim here must match the scopes the install actually requests.

import { ShieldCheck } from '../../../../../components/glyphs';
import { Card } from '@repo/ui/card';

export function PermissionsNote() {
    return (
        <Card>
            <div className="flex items-center gap-2 mb-3">
                <ShieldCheck className="w-4 h-4 text-success" />
                <h2 className="text-sm font-semibold">What the agent can and cannot do</h2>
            </div>
            <ul className="space-y-2 text-xs text-muted">
                <li>
                    <span className="font-medium text-current">Read-only.</span> The app requests no
                    write permissions. It cannot refund, cancel, or edit anything in your store.
                </li>
                <li>
                    <span className="font-medium text-current">Identity is verified.</span> Order
                    details are released only when the shopper provides both their email address
                    and the matching order number.
                </li>
                <li>
                    <span className="font-medium text-current">Tokens are encrypted.</span> Your
                    access token is encrypted at rest and never appears in logs, traces, or prompts.
                </li>
            </ul>
        </Card>
    );
}
