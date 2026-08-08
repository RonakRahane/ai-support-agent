// A failed re-read never turns a successful write into a failure.

export async function runWrite(
    action: () => Promise<unknown>,
    {
        onError,
        afterwards,
    }: {
        onError: (err: unknown) => void;
        afterwards: () => Promise<unknown>;
    },
): Promise<boolean> {
    let succeeded = false;
    try {
        await action();
        succeeded = true;
    } catch (err) {
        onError(err);
    } finally {
        try {
            await afterwards();
        } catch {
            // Show the write's own error; a failed re-read would only blur it.
        }
    }
    return succeeded;
}
