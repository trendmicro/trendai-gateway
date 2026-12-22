const NANO_DIGITS = 9;

export interface FormatUsdOptions {
    /** A BCP 47 locale. Defaults to the runtime's. */
    locale?: string;
    /** Defaults to 2. */
    minimumFractionDigits?: number;
    /** Defaults to the minimum, or 2. */
    maximumFractionDigits?: number;
}

/** The USD amount of a nano-USD string, which the API uses for every money field. */
export function usdFromNano(nano: string): number {
    return Number(BigInt(nano)) / 10 ** NANO_DIGITS;
}

/** The nano-USD string of a USD amount, rounded half up to a whole nano. */
export function nanoFromUsd(usd: number | string): string {
    const text = typeof usd === "number" ? usd.toFixed(NANO_DIGITS + 1) : usd.trim();
    const match = /^([+-]?)(\d*)(?:\.(\d*))?$/.exec(text);
    if (!match || (match[2] === "" && !match[3])) throw new RangeError(`not a USD amount: ${String(usd)}`);
    const [, sign, whole = "", fraction = ""] = match;
    const digits = fraction.padEnd(NANO_DIGITS + 1, "0");
    let nano = BigInt((whole || "0") + digits.slice(0, NANO_DIGITS));
    if (digits.charCodeAt(NANO_DIGITS) >= 53) nano += 1n;
    return (sign === "-" && nano !== 0n ? "-" : "") + nano.toString();
}

/** A nano-USD string as a currency string, such as `$1,234.50`. */
export function formatUsd(nano: string, options: FormatUsdOptions = {}): string {
    const minimumFractionDigits = options.minimumFractionDigits ?? 2;
    return new Intl.NumberFormat(options.locale, {
        style: "currency",
        currency: "USD",
        minimumFractionDigits,
        maximumFractionDigits: Math.max(options.maximumFractionDigits ?? minimumFractionDigits, minimumFractionDigits),
    }).format(usdFromNano(nano));
}
