export function niceTicks(max: number, count = 3): number[] {
    if (!Number.isFinite(max) || max <= 0) return [0, 1];
    const rough = max / count;
    const magnitude = 10 ** Math.floor(Math.log10(rough));
    const residual = rough / magnitude;
    const step = (residual <= 1 ? 1 : residual <= 2 ? 2 : residual <= 2.5 ? 2.5 : residual <= 5 ? 5 : 10) * magnitude;
    const top = Math.ceil(max / step) * step;
    const ticks: number[] = [];
    for (let v = 0; v <= top + step / 2; v += step) ticks.push(Number(v.toFixed(6)));
    return ticks;
}

// Every step-th label and always the last, which replaces its neighbour when the two would collide.
export function labelIndexes(count: number, maxLabels = 7): number[] {
    if (count <= 0) return [];
    const step = Math.max(1, Math.ceil(count / maxLabels));
    const kept: number[] = [];
    for (let i = 0; i < count; i += step) kept.push(i);
    if (kept[kept.length - 1] !== count - 1) {
        if (kept.length > 1 && count - 1 - kept[kept.length - 1]! < step) kept.pop();
        kept.push(count - 1);
    }
    return kept;
}

export function indexAt(x: number, left: number, width: number, count: number): number | null {
    if (count <= 0 || width <= 0) return null;
    const ratio = (x - left) / width;
    if (ratio < 0 || ratio > 1) return null;
    return Math.min(count - 1, Math.max(0, Math.floor(ratio * count)));
}

// "Sep 16" in English on both server and browser, so the rendered labels match.
export function shortDate(iso: string): string {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
    const d = new Date(`${iso}T00:00:00Z`);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
}

export function longDate(iso: string): string {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
    const d = new Date(`${iso}T00:00:00Z`);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
}

// Monotone cubic interpolation: the curve never overshoots a data value.
export function smoothPath(points: { x: number; y: number }[]): string {
    if (points.length === 0) return '';
    if (points.length === 1) return `M${points[0]!.x},${points[0]!.y}`;
    if (points.length === 2) return `M${points[0]!.x},${points[0]!.y}L${points[1]!.x},${points[1]!.y}`;
    const n = points.length;
    const dx: number[] = [], dy: number[] = [], m: number[] = [];
    for (let i = 0; i < n - 1; i++) {
        dx.push(points[i + 1]!.x - points[i]!.x);
        dy.push(points[i + 1]!.y - points[i]!.y);
        m.push(dy[i]! / (dx[i]! || 1));
    }
    const t: number[] = [m[0]!];
    for (let i = 1; i < n - 1; i++) {
        const a = m[i - 1]!, b = m[i]!;
        t.push(a * b <= 0 ? 0 : (3 * (dx[i - 1]! + dx[i]!)) / ((2 * dx[i]! + dx[i - 1]!) / a + (dx[i]! + 2 * dx[i - 1]!) / b));
    }
    t.push(m[n - 2]!);
    let d = `M${points[0]!.x},${points[0]!.y}`;
    for (let i = 0; i < n - 1; i++) {
        const p0 = points[i]!, p1 = points[i + 1]!;
        const h = dx[i]! / 3;
        d += `C${p0.x + h},${p0.y + t[i]! * h},${p1.x - h},${p1.y - t[i + 1]! * h},${p1.x},${p1.y}`;
    }
    return d;
}

export function unbrokenRuns(values: readonly (number | null)[]): number[][] {
    const runs: number[][] = [];
    let run: number[] = [];
    values.forEach((value, i) => {
        if (value === null || !Number.isFinite(value)) {
            if (run.length > 0) runs.push(run);
            run = [];
        } else {
            run.push(i);
        }
    });
    if (run.length > 0) runs.push(run);
    return runs;
}

export function singular(unit: string, count: number): string {
    return count === 1 && unit.endsWith('s') ? unit.slice(0, -1) : unit;
}
