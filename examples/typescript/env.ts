export function env(name: string, fallback?: string): string {
    const value = process.env[name] ?? fallback;
    if (!value) {
        console.error(`Set ${name}.`);
        process.exit(2);
    }
    return value;
}

export function gatewayUrl(): string {
    return env("AIGW_GATEWAY_URL").replace(/\/+$/, "");
}
