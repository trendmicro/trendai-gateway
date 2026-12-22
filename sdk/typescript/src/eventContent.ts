import type { TrendAIGateway } from "./client.js";
import type { RequestOptions } from "./runtime/index.js";
import type { EventContentBody, EventContentEntry, EventContentResult } from "./types.js";

/** The most ids one request to `POST /events/content` takes, one search page. */
export const EVENT_CONTENT_BATCH = 1000;

/**
 * Reads the content of any number of events: batches of one search page, each followed until the server's byte budget
 * has let every id through, merged into one result with each body once. `truncated` and `remaining` are never set.
 */
export async function fetchEventContent(client: TrendAIGateway, ids: Iterable<string>, options?: RequestOptions): Promise<EventContentResult> {
    const unique = [...new Set(ids)];
    const events: EventContentEntry[] = [];
    const bodies: Record<string, EventContentBody> = {};
    const missing: string[] = [];
    for (let at = 0; at < unique.length; at += EVENT_CONTENT_BATCH) {
        let rest = unique.slice(at, at + EVENT_CONTENT_BATCH);
        while (rest.length > 0) {
            const res = await client.events.getEventContent({ ids: rest }, options);
            events.push(...res.events);
            Object.assign(bodies, res.bodies);
            missing.push(...res.missing);
            const remaining = res.truncated ? (res.remaining ?? []) : [];
            if (res.truncated && (remaining.length === 0 || remaining.length >= rest.length)) {
                throw new Error("the server returned no event of the ids it left out");
            }
            rest = remaining;
        }
    }
    return { events, bodies, missing };
}
