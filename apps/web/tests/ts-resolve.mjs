const CANDIDATES = ['.ts', '.tsx', '/index.ts', '/index.tsx'];

export async function resolve(specifier, context, nextResolve) {
    try {
        return await nextResolve(specifier, context);
    } catch (error) {
        if (!specifier.startsWith('.')) throw error;
        for (const suffix of CANDIDATES) {
            try {
                return await nextResolve(specifier + suffix, context);
            } catch {
                // Swallowed on purpose: the original error is rethrown below, so a real typo still reads as one.
            }
        }
        throw error;
    }
}
