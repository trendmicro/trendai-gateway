import type { Resolved } from "./config.js";
import { fromResponse, headerRecord } from "./errors.js";
import { fernOptions, type RequestOptions } from "./options.js";

export type Follow = (link: string) => Promise<unknown>;

function parseBody(text: string): unknown {
    try {
        return text === "" ? undefined : JSON.parse(text);
    } catch {
        return undefined;
    }
}

/**
 * Fetches the next page of the list at `path`, with the options of the call
 * that started the list. Only the query of the link is used, on the client's
 * own base URL and that path, so the credential goes to the host the client
 * was configured with whatever the link names.
 */
export function followLinks(send: typeof fetch, cfg: Resolved): (path: string, link: string, options?: RequestOptions) => Promise<unknown> {
    return async (path, link, options) => {
        const url = new URL(cfg.baseUrl + path);
        url.search = new URL(link, url).search;
        const credential = typeof cfg.apiKey === "function" ? await cfg.apiKey() : cfg.apiKey;
        const call = fernOptions(options);
        const response = await send(url.toString(), {
            method: "GET",
            headers: { ...(cfg.headers ?? {}), Authorization: `Bearer ${credential}`, "TMV1-User-Agent": cfg.userAgent, Accept: "application/json", ...call?.headers },
            signal: call?.abortSignal,
        });
        const text = await response.text();
        if (response.status >= 300) throw fromResponse(response.status, headerRecord(response.headers), parseBody(text));
        return text === "" ? undefined : JSON.parse(text);
    };
}
