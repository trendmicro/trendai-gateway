import { DEFAULT_RETRIES, DEFAULT_TIMEOUT_SECONDS, ENV_API_KEY, ENV_BASE_URL, ENV_REGION, USER_AGENT_NAME } from "./names.js";

export type ApiKey = string | (() => string | Promise<string>);

export interface ClientOptions {
    /** A Vision One region, such as `us`. Resolved to its API address. */
    region?: string;
    /** The full API base URL of a self-hosted server, for example `https://admin.example.com/internal/gw/v1`. */
    baseUrl?: string;
    /** The API key. Defaults to the `AIGW_API_KEY` environment variable. */
    apiKey?: ApiKey;
    /** Seconds each attempt may take. Defaults to 60. */
    timeout?: number;
    /** Retries after a failed attempt. Defaults to 2. */
    maxRetries?: number;
    headers?: Record<string, string>;
    /** A replacement for the global `fetch`. It is wrapped by the retry policy. */
    fetch?: typeof fetch;
    /** Names the calling application in the user agent. */
    app?: string;
}

export interface Resolved {
    baseUrl: string;
    apiKey: ApiKey;
    userAgent: string;
    timeout: number;
    maxRetries: number;
    headers: Record<string, string> | undefined;
}

const PLATFORMS: Record<string, string> = { darwin: "darwin", linux: "linux", win32: "windows" };
const ARCHS: Record<string, string> = { x64: "amd64", arm64: "arm64" };

export function userAgent(version: string, app: string | undefined): string {
    const proc = typeof process === "undefined" ? undefined : process;
    const os = (proc && PLATFORMS[proc.platform]) ?? "unknown";
    const arch = (proc && ARCHS[proc.arch]) ?? "unknown";
    return `${USER_AGENT_NAME}/${version} (${os}; ${arch}${app ? `; app=${app}` : ""})`;
}

function regionUrl(regions: Record<string, string>, region: string): string {
    const url = regions[region];
    if (url !== undefined) return url;
    const known = Object.keys(regions).sort();
    if (known.length === 0) throw new Error("this build of the SDK knows no regions: pass baseUrl");
    throw new Error(`unknown region '${region}': use one of ${known.join(", ")}`);
}

export function resolve(
    version: string,
    regions: Record<string, string>,
    options: ClientOptions,
    env: Record<string, string | undefined> = typeof process === "undefined" ? {} : process.env,
): Resolved {
    const apiKey = options.apiKey ?? (env[ENV_API_KEY] || undefined);
    if (apiKey === undefined) throw new Error(`no API credential, pass apiKey or set ${ENV_API_KEY}`);
    if (options.region && options.baseUrl) throw new Error("pass region or baseUrl, not both");
    const envRegion = env[ENV_REGION] || undefined;
    const envUrl = env[ENV_BASE_URL] || undefined;
    let url: string;
    if (options.baseUrl) url = options.baseUrl;
    else if (options.region) url = regionUrl(regions, options.region);
    else if (envUrl) url = envUrl;
    else if (envRegion) url = regionUrl(regions, envRegion);
    else throw new Error(`no region: pass region, or baseUrl for a self-hosted server, or set ${ENV_REGION}`);
    return {
        baseUrl: url.replace(/\/+$/, ""),
        apiKey,
        userAgent: userAgent(version, options.app),
        timeout: options.timeout ?? DEFAULT_TIMEOUT_SECONDS,
        maxRetries: options.maxRetries ?? DEFAULT_RETRIES,
        headers: options.headers,
    };
}
