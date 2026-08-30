export function JsonBlock({ label, value }: { label: string; value: unknown }) {
    if (value === null || value === undefined) return null;
    if (typeof value === 'object' && Object.keys(value as object).length === 0) return null;

    return (
        <div>
            <p className="text-[11px] text-muted mb-1">{label}</p>
            <pre className="text-[11px] bg-base border border-ghost rounded p-2 overflow-x-auto max-h-56 overflow-y-auto">
                {JSON.stringify(value, null, 2)}
            </pre>
        </div>
    );
}
