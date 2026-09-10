'use client';

// This only hides buttons; the server refuses everyone but workspace admins.

import { useViewer } from '../admin/useViewer';
import { atLeast } from '../../lib/roles';

export function useCanDelete(): boolean {
    const { viewer } = useViewer();
    return atLeast(viewer?.role, 'admin');
}
