import { translate } from "./errors.js";
import type { Follow } from "./follow.js";

export interface FernPage<T> extends AsyncIterable<T> {
    data: T[];
    response: unknown;
    hasNextPage(): boolean;
    getNextPage(): Promise<unknown>;
}

export interface PageOfItems<T> {
    items: T[];
    total: number | undefined;
}

type Body<T> = { items?: T[]; nextLink?: string; totalCount?: unknown };

/**
 * Iterates every item of a list across its pages. The first page is fetched
 * when the pager is first used, and a request that fails is reported there.
 */
export class Pager<T> implements AsyncIterable<T> {
    private head: Promise<FernPage<unknown>> | undefined;

    constructor(
        private readonly load: () => Promise<FernPage<unknown>>,
        private readonly follow: Follow,
    ) {}

    private firstPage(): Promise<FernPage<unknown>> {
        this.head ??= this.load().catch((err: unknown) => {
            this.head = undefined;
            throw translate(err);
        });
        return this.head;
    }

    /** The count of matching items reported with the first page, when the server computed it. */
    async total(): Promise<number | undefined> {
        const total = ((await this.firstPage()).response as Body<T> | undefined)?.totalCount;
        return typeof total === "number" ? total : undefined;
    }

    /** The body of the first page, for what a response carries besides its items, such as the measures of a report. */
    async firstResponse(): Promise<unknown> {
        return (await this.firstPage()).response;
    }

    async *[Symbol.asyncIterator](): AsyncIterator<T> {
        for await (const page of this.pages()) yield* page.items;
    }

    async *pages(): AsyncGenerator<PageOfItems<T>> {
        const total = await this.total();
        let page = (await this.firstPage()).response as Body<T>;
        let followed: string | undefined;
        for (;;) {
            yield { items: [...(page.items ?? [])], total };
            if (!page.nextLink) return;
            if (page.nextLink === followed) throw new Error(`the server returned the same nextLink twice: ${followed}`);
            followed = page.nextLink;
            try {
                page = (await this.follow(followed)) as Body<T>;
            } catch (err) {
                throw translate(err);
            }
        }
    }

    /** The items as an array. Stops after `limit` items without fetching further pages. */
    async toArray(options: { limit?: number } = {}): Promise<T[]> {
        const { limit } = options;
        if (limit !== undefined && (!Number.isInteger(limit) || limit < 0)) throw new RangeError("limit must be a non-negative integer");
        const out: T[] = [];
        if (limit === 0) return out;
        for await (const item of this) {
            out.push(item);
            if (limit !== undefined && out.length >= limit) break;
        }
        return out;
    }

    /** The first item, or undefined when the list is empty. */
    async first(): Promise<T | undefined> {
        return (await this.toArray({ limit: 1 }))[0];
    }
}
