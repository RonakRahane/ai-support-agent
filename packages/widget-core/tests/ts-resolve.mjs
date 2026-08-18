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
                // Try the next shape; if none exists the original error is rethrown, so a typo still reads as one.
            }
        }
        throw error;
    }
}
