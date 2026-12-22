import { MAX_RETRIES_HEADER, TIMEOUT_HEADER } from "./retry.js";

export interface RequestOptions {
    /** Extra headers for this request. */
    headers?: Record<string, string>;
    /** Seconds each attempt may take. Overrides the client's `timeout`. */
    timeout?: number;
    /** Retries after a failed attempt. Overrides the client's `maxRetries`. */
    maxRetries?: number;
    /** Aborts this request, including the wait between retries. */
    abortSignal?: AbortSignal;
}

/** Any model read from the API carries the ETag of the response. */
export type Versioned<T> = T & { etag?: string };

/** An ETag, a model read from the API, or "auto" to read the current ETag first. */
export type IfMatch = string | { etag?: string } | undefined;

type FlagHeader = "TMV1-Force" | "TMV1-Force-Plan" | "TMV1-Dry-Run" | "TMV1-Idempotency-Key";

/** The typed flags a request takes in place of the TMV1 headers it declares. */
export type FlagProps<R> = ("TMV1-Force" extends keyof R ? { force?: boolean } : unknown) &
    ("TMV1-Force-Plan" extends keyof R ? { forcePlan?: string } : unknown) &
    ("TMV1-Dry-Run" extends keyof R ? { dryRun?: boolean } : unknown) &
    ("TMV1-Idempotency-Key" extends keyof R ? { idempotencyKey?: string } : unknown);

/** A request with its TMV1 headers replaced by typed flags. */
export type Flagged<R> = Omit<R, FlagHeader> & FlagProps<R>;

interface Flags {
    force?: boolean;
    forcePlan?: string;
    dryRun?: boolean;
    idempotencyKey?: string;
}

function headersOf({ force, forcePlan, dryRun, idempotencyKey }: Flags, keyed: boolean): Record<string, string> {
    const out: Record<string, string> = {};
    if (force !== undefined) out["TMV1-Force"] = String(force);
    if (forcePlan !== undefined) out["TMV1-Force-Plan"] = forcePlan;
    if (dryRun !== undefined) out["TMV1-Dry-Run"] = String(dryRun);
    if (keyed) out["TMV1-Idempotency-Key"] = idempotencyKey ?? globalThis.crypto.randomUUID();
    else if (idempotencyKey !== undefined) out["TMV1-Idempotency-Key"] = idempotencyKey;
    return out;
}

/**
 * The request with its typed flags as the headers Fern sends. With `keyed`,
 * the request carries an idempotency key, generated when the caller gave none.
 */
export function withFlags<R>(request: object, keyed = false): R {
    const { force, forcePlan, dryRun, idempotencyKey, ...rest } = request as Flags;
    return { ...rest, ...headersOf({ force, forcePlan, dryRun, idempotencyKey }, keyed) } as R;
}

/** As `withFlags`, for a body that Fern wraps: the body, and the flags as its headers. */
export function withFlagsOn<R>(request: object, keyed = false): R {
    const { force, forcePlan, dryRun, idempotencyKey, ...body } = request as Flags;
    return { body, ...headersOf({ force, forcePlan, dryRun, idempotencyKey }, keyed) } as R;
}

/** The options as the generated client takes them. */
export function fernOptions(options?: RequestOptions): { headers?: Record<string, string>; abortSignal?: AbortSignal } | undefined {
    if (options === undefined) return undefined;
    const headers: Record<string, string> = { ...options.headers };
    if (options.timeout !== undefined) headers[TIMEOUT_HEADER] = String(options.timeout);
    if (options.maxRetries !== undefined) headers[MAX_RETRIES_HEADER] = String(options.maxRetries);
    return { headers, abortSignal: options.abortSignal };
}
