// Timeouts and network failures have status 0; signed_out is raised before any request is sent.

export type NoAnswer = 'timeout' | 'network' | 'signed_out';

export class ApiError extends Error {
    constructor(
        message: string,
        readonly status: number,
        readonly path: string,
        readonly noAnswer: NoAnswer | null = null,
    ) {
        super(message);
        this.name = 'ApiError';
    }

    get isUnauthorized(): boolean {
        return this.status === 401;
    }

    get isTimeout(): boolean {
        return this.noAnswer === 'timeout';
    }

    get isUnavailable(): boolean {
        return this.status === 503;
    }

    get isNotFound(): boolean {
        return this.status === 404;
    }

    // 409 means someone else changed the ticket first; the right response is to look again.
    get isConflict(): boolean {
        return this.status === 409;
    }
}
