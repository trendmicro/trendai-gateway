import { ApiConnectionError, ApiTimeoutError, parseRetryAfter } from "./errors.js";

const RETRY_STATUSES = new Set([408, 429, 502, 503, 504]);
const KEYED_STATUSES = new Set([429, 500, 502, 503, 504]);
const IDEMPOTENT = new Set(["GET", "HEAD", "PUT", "DELETE", "OPTIONS"]);
const MAX_WAIT_SECONDS = 60;
const BASE_DELAY = 0.5;
const MAX_DELAY = 8;
const IDEMPOTENCY_HEADER = "TMV1-Idempotency-Key";
const IN_FLIGHT_CODE = "IdempotencyKeyInFlight";

/** Carry a request's own `maxRetries` and `timeout` to the retry policy. They are removed before the request is sent. */
export const MAX_RETRIES_HEADER = "X-Trendai-Max-Retries";
export const TIMEOUT_HEADER = "X-Trendai-Timeout";

export interface RetryOptions {
    maxRetries: number;
    /** Seconds each attempt may take. */
    timeout?: number;
    sleep?: (seconds: number, signal?: AbortSignal) => Promise<void>;
}

function methodOf(input: Parameters<typeof fetch>[0], init?: RequestInit): string {
    if (init?.method) return init.method.toUpperCase();
    if (typeof input === "object" && "method" in input) return input.method.toUpperCase();
    return "GET";
}

/** True when the request never reached the server, so any method may be sent again. */
function connectFailure(err: unknown): boolean {
    const code = (err as { cause?: { code?: string } } | undefined)?.cause?.code ?? (err as { code?: string } | undefined)?.code;
    return code === "ECONNREFUSED" || code === "ENOTFOUND" || code === "EAI_AGAIN" || code === "UND_ERR_CONNECT_TIMEOUT" || code === "ECONNECT";
}

export function retryableStatus(method: string, status: number, keyed = false): boolean {
    if (keyed) return KEYED_STATUSES.has(status);
    if (!RETRY_STATUSES.has(status)) return false;
    return status === 429 || IDEMPOTENT.has(method);
}

export function retryableError(method: string, err: unknown, keyed = false): boolean {
    if ((err as { name?: string } | undefined)?.name === "AbortError") return false;
    return keyed || connectFailure(err) || IDEMPOTENT.has(method);
}

export function delaySeconds(attempt: number, headers: Record<string, string> | undefined, random: () => number = Math.random): number {
    if (headers) {
        const wait = parseRetryAfter(headers);
        if (wait !== undefined) return Math.min(wait, MAX_WAIT_SECONDS);
    }
    return Math.min(BASE_DELAY * 2 ** attempt, MAX_DELAY) * (0.5 + random() / 2);
}

function headerRecord(h: Headers): Record<string, string> {
    const out: Record<string, string> = {};
    h.forEach((v, k) => {
        out[k] = v;
    });
    return out;
}

function plainHeaders(init: HeadersInit | undefined): Record<string, string> {
    if (init === undefined) return {};
    if (init instanceof Headers) return headerRecord(init);
    if (Array.isArray(init)) return Object.fromEntries(init);
    return { ...init };
}

function take(headers: Record<string, string>, name: string): string | undefined {
    const key = Object.keys(headers).find((k) => k.toLowerCase() === name.toLowerCase());
    if (key === undefined) return undefined;
    const value = headers[key];
    delete headers[key];
    return value;
}

function sleepFor(seconds: number, signal?: AbortSignal): Promise<void> {
    return new Promise<void>((resolve, reject) => {
        if (signal?.aborted) return reject(signal.reason);
        const onAbort = (): void => {
            clearTimeout(timer);
            reject(signal?.reason);
        };
        const timer = setTimeout(() => {
            signal?.removeEventListener("abort", onAbort);
            resolve();
        }, seconds * 1000);
        signal?.addEventListener("abort", onAbort, { once: true });
    });
}

function typed(err: unknown, caller: AbortSignal | undefined): unknown {
    if (caller?.aborted) return err;
    if (err instanceof DOMException && err.name === "TimeoutError") return new ApiTimeoutError(err.message, { cause: err });
    if (err instanceof TypeError) return new ApiConnectionError(err.message, { cause: err });
    return err;
}

async function inFlight(response: Response): Promise<boolean> {
    if (response.status !== 409) return false;
    const body = (await response.clone().json().catch(() => undefined)) as { error?: { code?: unknown } } | undefined;
    return body?.error?.code === IN_FLIGHT_CODE;
}

/** A fetch that applies the SDK retry policy. */
export function retryingFetch(inner: typeof fetch, options: RetryOptions): typeof fetch {
    const sleep = options.sleep ?? sleepFor;
    return async (input, init) => {
        const method = methodOf(input, init);
        const headers = plainHeaders(init?.headers);
        const limit = Number(take(headers, MAX_RETRIES_HEADER) ?? options.maxRetries);
        const timeout = take(headers, TIMEOUT_HEADER);
        const seconds = timeout === undefined ? options.timeout : Number(timeout);
        const keyed = Object.keys(headers).some((k) => k.toLowerCase() === IDEMPOTENCY_HEADER.toLowerCase());
        const caller = init?.signal ?? undefined;
        for (let attempt = 0; ; attempt++) {
            let signal = caller;
            if (seconds !== undefined) {
                const limitSignal = AbortSignal.timeout(seconds * 1000);
                signal = signal ? AbortSignal.any([signal, limitSignal]) : limitSignal;
            }
            let response: Response;
            try {
                response = await inner(input, { ...init, headers, signal });
            } catch (err) {
                if (caller?.aborted || attempt >= limit || !retryableError(method, err, keyed)) throw typed(err, caller);
                await sleep(delaySeconds(attempt, undefined), caller);
                continue;
            }
            if (attempt > 0 && method === "DELETE" && response.status === 404) {
                await response.body?.cancel();
                return new Response(null, { status: 204 });
            }
            if (attempt >= limit) return response;
            if (keyed && response.status === 409) {
                if (!(await inFlight(response))) return response;
            } else if (!retryableStatus(method, response.status, keyed)) {
                return response;
            }
            const wait = delaySeconds(attempt, headerRecord(response.headers));
            await response.body?.cancel();
            await sleep(wait, caller);
        }
    };
}
