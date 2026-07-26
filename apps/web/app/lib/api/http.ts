// The Authorization header is attached only here.

import { dedupe, invalidateAfterWrite } from './cache';
import { ApiError } from './errors';
import { unauthorized } from './session';

export { ApiError } from './errors';
export { onUnauthorized } from './session';

export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export type TokenGetter = () => Promise<string | null>;

export const DEFAULT_REQUEST_MS = 30_000;
export const MODEL_REQUEST_MS = 90_000;
export const LONG_REQUEST_MS = 120_000;

const SIGNED_OUT_MESSAGE = 'Your session has ended. Sign in again to continue.';

async function bearer(getToken: TokenGetter, path: string): Promise<string> {
    const token = await getToken();
    if (token) return token;
    unauthorized('signed_out');
    throw new ApiError(SIGNED_OUT_MESSAGE, 401, path, 'signed_out');
}

// The deadline also covers the body: a server that stalls after the status line would hang res.json().
async function exchange<T>(
    path: string,
    init: RequestInit,
    timeoutMs: number,
    read: (res: Response) => Promise<T>,
): Promise<T> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    const timedOut = () => new ApiError(
        `The server did not answer within ${Math.round(timeoutMs / 1000)} seconds. Try again in a moment.`,
        0, path, 'timeout',
    );
    try {
        let res: Response;
        try {
            res = await fetch(`${API_URL}${path}`, { ...init, signal: controller.signal });
        } catch {
            throw controller.signal.aborted
                ? timedOut()
                : new ApiError('Could not reach the server. Check your connection and try again.', 0, path, 'network');
        }
        try {
            return await read(res);
        } catch (err) {
            if (controller.signal.aborted && !(err instanceof ApiError)) throw timedOut();
            throw err;
        }
    } finally {
        clearTimeout(timer);
    }
}

async function failure(res: Response, path: string): Promise<ApiError> {
    if (res.status === 401) unauthorized('rejected');
    return new ApiError(await readErrorMessage(res), res.status, path);
}

interface RequestOptions {
    method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
    body?: unknown;
    allowNotFound?: boolean;
    fresh?: boolean;
    timeoutMs?: number;
}

export async function request<T>(
    getToken: TokenGetter,
    path: string,
    options: RequestOptions = {},
): Promise<T> {
    const {
        method = 'GET', body, allowNotFound = false, fresh = false, timeoutMs = DEFAULT_REQUEST_MS,
    } = options;

    if (method !== 'GET') {
        let result: T;
        try {
            result = await send<T>(getToken, path, method, body, allowNotFound, timeoutMs);
        } catch (err) {
            // A 404 still means cached lists showing the row are out of date.
            if (err instanceof ApiError && err.status === 404) invalidateAfterWrite(path);
            throw err;
        }
        invalidateAfterWrite(path);
        return result;
    }

    return dedupe(path, () => send<T>(getToken, path, method, body, allowNotFound, timeoutMs), { fresh });
}

async function send<T>(
    getToken: TokenGetter,
    path: string,
    method: string,
    body: unknown,
    allowNotFound: boolean,
    timeoutMs: number,
): Promise<T> {
    const headers: Record<string, string> = { Authorization: `Bearer ${await bearer(getToken, path)}` };
    if (body !== undefined) headers['Content-Type'] = 'application/json';

    return exchange(path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
    }, timeoutMs, async (res) => {
        if (res.status === 404 && allowNotFound) {
            return null as T;
        }

        if (!res.ok) {
            throw await failure(res, path);
        }

        if (res.status === 204) return undefined as T;

        return (await res.json()) as T;
    });
}

// Never set Content-Type here: the browser adds the multipart boundary itself.
export async function requestForm<T>(
    getToken: TokenGetter,
    path: string,
    form: FormData,
    timeoutMs: number = LONG_REQUEST_MS,
): Promise<T> {
    const headers: Record<string, string> = { Authorization: `Bearer ${await bearer(getToken, path)}` };

    const result = await exchange(path, { method: 'POST', headers, body: form }, timeoutMs, async (res) => {
        if (!res.ok) {
            throw await failure(res, path);
        }
        return (await res.json()) as T;
    });
    invalidateAfterWrite(path);
    return result;
}

export async function requestText(
    getToken: TokenGetter,
    path: string,
    timeoutMs: number = LONG_REQUEST_MS,
): Promise<string> {
    const headers: Record<string, string> = { Authorization: `Bearer ${await bearer(getToken, path)}` };

    return exchange(path, { method: 'GET', headers }, timeoutMs, async (res) => {
        if (!res.ok) {
            throw await failure(res, path);
        }
        return res.text();
    });
}

async function readErrorMessage(res: Response): Promise<string> {
    try {
        const payload = await res.json();

        const enveloped = payload?.error?.message;
        if (typeof enveloped === 'string' && enveloped) return enveloped;

        const detail = payload?.detail;
        if (typeof detail === 'string') return detail;
        if (Array.isArray(detail) && detail.length > 0) {
            return detail.map((d: { msg?: string }) => d?.msg ?? String(d)).join('; ');
        }
    } catch {
    }
    return res.statusText || `Request failed with status ${res.status}`;
}

export function errorMessage(err: unknown): string {
    if (err instanceof ApiError) return err.message;
    if (err instanceof Error) return err.message;
    return 'Something went wrong. Please try again.';
}
