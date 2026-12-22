export interface ErrorInit {
    status: number;
    code?: string;
    message?: string;
    requestId?: string;
    retryAfter?: number;
    headers?: Record<string, string>;
    body?: unknown;
    target?: string;
    innerCode?: string;
    details?: ErrorDetail[];
    planToken?: string;
}

/** One resource an error refers to. `kind` is an open set, so an unrecognised
 *  kind still has an id and a name to show. */
export interface ErrorDetail {
    kind: string;
    id: string;
    name?: string;
    /** What a forced delete does to this resource: `deleted` or `unlinked`. Open set. */
    action?: string;
}

/** An error response from the API. */
export class ApiError extends Error {
    readonly status: number;
    readonly code: string;
    readonly requestId: string;
    readonly retryAfter: number | undefined;
    readonly headers: Record<string, string>;
    readonly body: unknown;
    readonly target: string;
    readonly innerCode: string;
    /** The resources the error is about, when it names more than one. A
     *  refused delete lists what depends on the resource here. */
    readonly details: ErrorDetail[];
    /** Identifies the plan `details` lists. Send it as `forcePlan` to delete only that plan. */
    readonly planToken: string;

    constructor(init: ErrorInit) {
        const code = init.code ?? "";
        const message = init.message ?? "";
        super(message || code || String(init.status));
        Object.setPrototypeOf(this, new.target.prototype);
        this.name = new.target.name;
        this.status = init.status;
        this.code = code;
        this.requestId = init.requestId ?? "";
        this.retryAfter = init.retryAfter;
        this.headers = init.headers ?? {};
        this.body = init.body;
        this.target = init.target ?? "";
        this.innerCode = init.innerCode ?? "";
        this.details = init.details ?? [];
        this.planToken = init.planToken ?? "";
    }
}

/** No response arrived: the connection failed or the request could not be sent. `status` is 0. */
export class ApiConnectionError extends ApiError {
    constructor(message: string, options?: { cause?: unknown }) {
        super({ status: 0, message });
        if (options?.cause !== undefined) this.cause = options.cause;
    }
}

/** The request timed out. */
export class ApiTimeoutError extends ApiConnectionError {}

export class BadRequestError extends ApiError {}
export class UnauthorizedError extends ApiError {}
export class ForbiddenError extends ApiError {}
export class NotFoundError extends ApiError {}
export class ConflictError extends ApiError {}
export class PreconditionFailedError extends ApiError {}
export class RateLimitError extends ApiError {}
export class InternalServerError extends ApiError {}
export class ServiceUnavailableError extends ApiError {}

const byStatus = new Map<number, new (init: ErrorInit) => ApiError>([
    [400, BadRequestError],
    [401, UnauthorizedError],
    [403, ForbiddenError],
    [404, NotFoundError],
    [409, ConflictError],
    [412, PreconditionFailedError],
    [429, RateLimitError],
    [500, InternalServerError],
    [503, ServiceUnavailableError],
]);

/** The delay a response asks for with `retry-after-ms` or `Retry-After`, in seconds. */
export function parseRetryAfter(headers: Record<string, string>, now: () => number = Date.now): number | undefined {
    const lowered: Record<string, string> = {};
    for (const [k, v] of Object.entries(headers)) lowered[k.toLowerCase()] = v;
    const ms = lowered["retry-after-ms"];
    if (ms) {
        const n = Number(ms);
        if (Number.isFinite(n)) return Math.max(n / 1000, 0);
    }
    const value = lowered["retry-after"];
    if (!value) return undefined;
    const seconds = Number(value);
    if (Number.isFinite(seconds)) return Math.max(seconds, 0);
    const at = Date.parse(value);
    return Number.isNaN(at) ? undefined : Math.max((at - now()) / 1000, 0);
}

export function requestIdOf(headers: Record<string, string>): string {
    const lowered: Record<string, string> = {};
    for (const [k, v] of Object.entries(headers)) lowered[k.toLowerCase()] = v;
    return lowered["x-request-id"] ?? lowered["x-svp-request-id"] ?? "";
}

function field(obj: unknown, name: string): unknown {
    return typeof obj === "object" && obj !== null ? (obj as Record<string, unknown>)[name] : undefined;
}

export function fromResponse(status: number, headers: Record<string, string>, body: unknown): ApiError {
    const envelope = field(body, "error");
    const inner = field(envelope, "innererror");
    const Cls = byStatus.get(status) ?? ApiError;
    return new Cls({
        status,
        code: String(field(envelope, "code") ?? ""),
        message: String(field(envelope, "message") ?? ""),
        requestId: requestIdOf(headers),
        retryAfter: parseRetryAfter(headers),
        headers,
        body,
        target: String(field(inner, "target") ?? ""),
        innerCode: String(field(inner, "code") ?? ""),
        details: detailsOf(field(inner, "details")),
        planToken: String(field(inner, "planToken") ?? ""),
    });
}

function detailsOf(raw: unknown): ErrorDetail[] {
    if (!Array.isArray(raw)) return [];
    return raw.flatMap((d) => {
        const kind = field(d, "kind");
        const id = field(d, "id");
        if (typeof kind !== "string" || typeof id !== "string") return [];
        const name = field(d, "name");
        const action = field(d, "action");
        return [
            {
                kind,
                id,
                ...(typeof name === "string" && name ? { name } : {}),
                ...(typeof action === "string" && action ? { action } : {}),
            },
        ];
    });
}

export function headerRecord(headers: Headers | undefined): Record<string, string> {
    const out: Record<string, string> = {};
    headers?.forEach((v, k) => {
        out[k] = v;
    });
    return out;
}

/** The public error for an error the generated client threw, or the error itself. */
export function translate(err: unknown): unknown {
    const e = err as { statusCode?: unknown; body?: unknown; rawResponse?: { headers?: Headers }; cause?: unknown } | undefined;
    if (e && typeof e.statusCode === "number" && !(err instanceof ApiError)) {
        return fromResponse(e.statusCode, headerRecord(e.rawResponse?.headers), e.body);
    }
    if (e && e.statusCode === undefined && (e.cause instanceof ApiError || isAbort(e.cause))) return e.cause;
    return err;
}

function isAbort(err: unknown): boolean {
    return err instanceof Error && err.name === "AbortError";
}
