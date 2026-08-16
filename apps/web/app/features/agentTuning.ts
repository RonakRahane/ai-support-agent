// These slider limits must match the server's.

export interface Bounds {
    readonly min: number;
    readonly max: number;
    readonly step: number;
}

export const TEMPERATURE_BOUNDS: Bounds = { min: 0, max: 1, step: 0.05 };

export const ESCALATION_THRESHOLD_BOUNDS: Bounds = { min: 0.2, max: 0.9, step: 0.05 };

// Round first (sliders give floats like 0.35000000000000003), then clamp, since browsers can step past max.
export function normalise(value: number, bounds: Bounds): number {
    if (!Number.isFinite(value)) return bounds.min;
    const rounded = Math.round(value * 100) / 100;
    return Math.min(bounds.max, Math.max(bounds.min, rounded));
}

export function formatDial(value: number): string {
    return value.toFixed(2);
}
