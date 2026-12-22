/** The header a list filter travels in. */
export const FILTER_HEADER = "TMV1-Filter";

export type FieldType = "string" | "number" | "boolean" | "dateTime";

const OR = 1;
const AND = 2;
const ATOM = 3;
const STRING_FUNCTIONS = ["contains", "startswith"];

const LITERAL = /'(?:[^']|'')*'/g;

function andOnly(expression: string): boolean {
    return /\b(?:appliesTo|flags)\b/.test(expression.replace(LITERAL, "''"));
}

/** A compiled TMV1-Filter expression. An empty expression filters nothing. Expressions of one list combine with or, and and not. */
export class Filter {
    readonly expression: string;
    readonly level: number;

    constructor(expression: string, level: number = ATOM) {
        this.expression = expression;
        this.level = level;
    }

    toString(): string {
        return this.expression;
    }

    private wrap(level: number): string {
        return this.level >= level ? this.expression : "(" + this.expression + ")";
    }

    private make(expression: string, level: number): this {
        return new (this.constructor as new (expression: string, level: number) => this)(expression, level);
    }

    private combine(other: this, joiner: string, level: number): this {
        if (this.expression === "" || other.expression === "") throw new Error("an empty filter cannot be combined");
        return this.make(this.wrap(level) + joiner + other.wrap(level), level);
    }

    or(other: this): this {
        if (andOnly(this.expression) || andOnly(other.expression)) throw new Error("an appliesTo or flags term combines with and only, not with or");
        return this.combine(other, " or ", OR);
    }

    and(other: this): this {
        return this.combine(other, " and ", AND);
    }

    not(): this {
        if (this.expression === "") throw new Error("an empty filter cannot be negated");
        if (andOnly(this.expression)) throw new Error("an appliesTo or flags term cannot be negated");
        return this.make("not " + this.wrap(ATOM), ATOM);
    }
}

/** The `kind:id` text an `appliesTo` filter takes, such as `team:<id>` or `model:<id>`. */
export function subject(kind: string, ref: string): string {
    return `${kind}:${ref}`;
}

/** True when any of the expressions is. At least one is needed. */
export function anyOf<X extends Filter>(terms: readonly [X, ...X[]]): X {
    const [first, ...rest] = terms;
    return rest.reduce((acc, term) => acc.or(term), first);
}

/** True when all of the expressions are. At least one is needed. */
export function allOf<X extends Filter>(terms: readonly [X, ...X[]]): X {
    const [first, ...rest] = terms;
    return rest.reduce((acc, term) => acc.and(term), first);
}

/** The operators of one filter field. Each yields an expression of the list. */
export class FieldOps<X extends Filter> {
    constructor(
        private readonly field: string,
        private readonly type: FieldType,
        private readonly create: new (expression: string) => X,
    ) {}

    protected term(op: string, value: unknown): X {
        if (op === "null") return new this.create(this.field + " eq null");
        if (op === "in") {
            const values = value as unknown[];
            if (values.length === 0) throw new Error("in needs at least one value");
            return new this.create(this.field + " in (" + values.map((v) => literal(this.type, v)).join(",") + ")");
        }
        if (STRING_FUNCTIONS.includes(op)) return new this.create(op + "(" + this.field + "," + literal(this.type, value) + ")");
        return new this.create(this.field + " " + op + " " + literal(this.type, value));
    }
}

/** One term of an orderBy: a sortable field and a direction. */
export interface Term<F extends string> {
    field: F;
    desc: boolean;
}

export function asc<F extends string>(field: F): Term<F> {
    return { field, desc: false };
}

export function desc<F extends string>(field: F): Term<F> {
    return { field, desc: true };
}

/** Compiles an order into the orderBy query parameter. A bare field sorts ascending. */
export function compileOrder<F extends string>(order: F | Term<F> | Array<F | Term<F>> | undefined): string | undefined {
    if (order === undefined) return undefined;
    const terms = Array.isArray(order) ? order : [order];
    return terms.map((t) => (typeof t === "string" ? t : t.desc ? t.field + " desc" : t.field)).join(",");
}

const OPERATORS = ["eq", "contains", "startswith", "in", "gt", "ge", "lt", "le", "null"] as const;

function quote(s: string): string {
    return "'" + s.replaceAll("'", "''") + "'";
}

function literal(type: FieldType, value: unknown): string {
    switch (type) {
        case "string":
            return quote(String(value));
        case "number":
            return String(value);
        case "boolean":
            return value ? "true" : "false";
        case "dateTime":
            return quote(value instanceof Date ? value.toISOString().replace(/\.\d{3}Z$/, "Z") : String(value));
    }
}

export function compileFilter<X extends Filter = Filter>(spec: Record<string, FieldType>, filter: object, create: new (expression: string, level: number) => X = Filter as unknown as new (expression: string, level: number) => X): X {
    const given = filter as Record<string, Record<string, unknown> | undefined>;
    for (const field of Object.keys(given)) {
        if (!(field in spec)) {
            throw new Error("unknown filter field " + field);
        }
    }
    const terms: string[] = [];
    for (const field of Object.keys(spec).sort()) {
        const ops = given[field];
        if (!ops) continue;
        const type = spec[field] as FieldType;
        for (const op of OPERATORS) {
            const value = ops[op];
            if (value === undefined) continue;
            if (op === "null") {
                if (value) terms.push(field + " eq null");
            } else if (op === "in") {
                const values = value as unknown[];
                if (values.length > 0) {
                    terms.push(field + " in (" + values.map((v) => literal(type, v)).join(",") + ")");
                }
            } else if (STRING_FUNCTIONS.includes(op)) {
                terms.push(op + "(" + field + "," + literal(type, value) + ")");
            } else {
                terms.push(field + " " + op + " " + literal(type, value));
            }
        }
    }
    return new create(terms.join(" and "), terms.length > 1 ? AND : ATOM);
}

/** The request body with its `filter` as text: a typed filter or an expression becomes the expression it compiles to, dropped when that is empty. */
export function bodyFilter<W>(request: { filter?: unknown }, compile: (filter: never) => Filter): W {
    const { filter, ...rest } = request;
    if (filter === undefined || typeof filter === "string") return request as W;
    const expression = (filter instanceof Filter ? filter : compile(filter as never)).expression;
    return (expression === "" ? rest : { ...rest, filter: expression }) as W;
}

/** The TMV1-Filter value of a request, from a typed filter or a raw expression, percent-encoded. */
export function filterHeader(filter: Filter | undefined, filterRaw: string | undefined): string | undefined {
    if (filter !== undefined && filterRaw !== undefined) throw new Error("pass filter or filterRaw, not both");
    const expression = filter !== undefined ? filter.expression || undefined : filterRaw;
    return expression === undefined ? undefined : encodeFilter(expression);
}

/**
 * Percent-encodes an expression for the TMV1-Filter header, which the server
 * decodes once as UTF-8: every "%", control character and non-ASCII byte
 * becomes %XX, and the rest of the expression stays readable.
 */
function encodeFilter(expression: string): string {
    let out = "";
    for (const byte of new TextEncoder().encode(expression)) {
        out += byte === 0x25 || byte < 0x20 || byte >= 0x7f ? "%" + byte.toString(16).toUpperCase().padStart(2, "0") : String.fromCharCode(byte);
    }
    return out;
}
