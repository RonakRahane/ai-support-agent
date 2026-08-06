// A counter, not an AbortController: it is the write that must be stopped, not the request.

export interface LatestGuard {
    begin: () => () => boolean;
    abandon: () => void;
}

export function createLatestGuard(): LatestGuard {
    let issued = 0;
    return {
        begin: () => {
            issued += 1;
            const mine = issued;
            return () => mine === issued;
        },
        abandon: () => { issued += 1; },
    };
}
