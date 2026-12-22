import { FILTER_HEADER, type Filter, compileOrder, filterHeader } from "./filter.js";
import { translate } from "./errors.js";
import { fernOptions, type IfMatch, type RequestOptions, type Versioned } from "./options.js";
import { Pager, type FernPage } from "./pager.js";

interface WithRaw<T> {
    withRawResponse(): Promise<{ data: T; rawResponse: { headers: Headers } }>;
}

type FernFn<Req, T> = (request: Req, options?: ReturnType<typeof fernOptions>) => WithRaw<T>;

async function guard<T>(run: () => Promise<T>): Promise<T> {
    try {
        return await run();
    } catch (err) {
        throw translate(err);
    }
}

function etagOf(value: IfMatch): string | undefined {
    if (value === undefined) return undefined;
    if (typeof value === "string") return value;
    if (!value.etag) throw new Error("ifMatch is a model without an etag: pass a model read from the API, or a string");
    return value.etag;
}

/** What a list call adds to the generated client's request: the filter header and the compiled orderBy. */
export interface ListExtra {
    headers: Record<string, string>;
    orderBy: string | undefined;
}

/** What every generated resource client shares. */
export class Runtime {
    constructor(private readonly follow: (path: string, link: string, options?: RequestOptions) => Promise<unknown>) {}

    call<T>(run: () => PromiseLike<T>): Promise<T> {
        return guard(async () => await run());
    }

    list<T>(
        path: string,
        run: (extra: ListExtra) => Promise<FernPage<T>>,
        filter: Filter | undefined,
        filterRaw: string | undefined,
        order: Parameters<typeof compileOrder>[0],
        options?: RequestOptions,
    ): Pager<T> {
        let extra: ListExtra | undefined;
        const prepared = (): ListExtra => {
            if (extra === undefined) {
                const header = filterHeader(filter, filterRaw);
                extra = { headers: header === undefined ? {} : { [FILTER_HEADER]: header }, orderBy: compileOrder(order) };
            }
            return extra;
        };
        return new Pager<T>(
            () => run(prepared()) as Promise<FernPage<unknown>>,
            (link) => this.follow(path, link, { ...options, headers: { ...options?.headers, ...prepared().headers } }),
        );
    }

    /** Sends a create. Resolves to the created resource, which carries the ETag of the response. */
    create<T>(run: () => WithRaw<unknown>): Promise<Versioned<T>> {
        return guard(async () => {
            const { data, rawResponse } = await run().withRawResponse();
            const etag = rawResponse.headers.get("etag") ?? undefined;
            return Object.assign({}, data, { etag }) as Versioned<T>;
        });
    }

    /** Sends a call and builds its typed result from the data headers of the answer. */
    callWithHeaders<R>(run: () => WithRaw<unknown>, headers: Record<string, [string, string]>): Promise<R> {
        return guard(async () => {
            const { rawResponse } = await run().withRawResponse();
            const result: Record<string, unknown> = {};
            for (const [name, [field, kind]] of Object.entries(headers)) {
                const value = rawResponse.headers.get(name);
                if (value !== null) result[field] = kind === "integer" ? Number(value) : value;
            }
            return result as R;
        });
    }

    get<T, Req extends object>(fn: FernFn<Req, T>, request: Req, options?: RequestOptions): Promise<Versioned<T>> {
        return guard(async () => {
            const { data, rawResponse } = await fn(request, fernOptions(options)).withRawResponse();
            const etag = rawResponse.headers.get("etag") ?? undefined;
            return Object.assign({}, data, { etag }) as Versioned<T>;
        });
    }

    /** Sends a write. `"auto"` reads the resource for its ETag first. Resolves to the new ETag. */
    write<Req extends object>(
        fn: FernFn<Req, unknown>,
        read: FernFn<never, unknown> | undefined,
        request: Req,
        ifMatch: IfMatch | "auto",
        options?: RequestOptions,
    ): Promise<string | undefined> {
        return guard(async () => {
            const body = await this.conditional(read, request, ifMatch, options);
            const { rawResponse } = await fn(body, fernOptions(options)).withRawResponse();
            return rawResponse.headers.get("etag") ?? undefined;
        });
    }

    /** Sends a write that answers with a resource. `"auto"` reads the resource for its ETag first. Resolves to the answer, which carries the new ETag. */
    action<T, Req extends object>(
        fn: FernFn<Req, T>,
        read: FernFn<never, unknown> | undefined,
        request: Req,
        ifMatch: IfMatch | "auto",
        options?: RequestOptions,
    ): Promise<Versioned<T>> {
        return guard(async () => {
            const body = await this.conditional(read, request, ifMatch, options);
            const { data, rawResponse } = await fn(body, fernOptions(options)).withRawResponse();
            const etag = rawResponse.headers.get("etag") ?? undefined;
            return Object.assign({}, data, { etag }) as Versioned<T>;
        });
    }

    /** Sends a dry-run write. Resolves to the resource as it would read after the write, which has no ETag. */
    preview<T, Req extends object>(
        fn: FernFn<Req, T | undefined>,
        read: FernFn<never, unknown> | undefined,
        request: Req,
        ifMatch: IfMatch | "auto",
        options?: RequestOptions,
    ): Promise<T> {
        return guard(async () => {
            const body = await this.conditional(read, request, ifMatch, options);
            const { data } = await fn(body, fernOptions(options)).withRawResponse();
            if (data === undefined) throw new Error("the server did not answer the preview with the resource");
            return data;
        });
    }

    private async conditional<Req extends object>(
        read: FernFn<never, unknown> | undefined,
        request: Req,
        ifMatch: IfMatch | "auto",
        options?: RequestOptions,
    ): Promise<Req> {
        let tag: string | undefined;
        if (ifMatch === "auto") {
            if (!read) throw new Error('ifMatch "auto" is not supported here: the resource cannot be read by its id');
            const current = await (read as FernFn<object, unknown>)("id" in request ? { id: request.id as string } : {}, fernOptions(options)).withRawResponse();
            tag = current.rawResponse.headers.get("etag") ?? undefined;
        } else {
            tag = etagOf(ifMatch);
        }
        return (tag === undefined ? request : { ...request, "If-Match": tag }) as Req;
    }
}
