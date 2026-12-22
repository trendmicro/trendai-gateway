const inspectCustom = Symbol.for("nodejs.util.inspect.custom");

function defaultEnv(): Record<string, string | undefined> {
    return typeof process === "undefined" ? {} : process.env;
}

export type SecretKind = "value" | "env" | "file";

/**
 * Where the API reads a credential from: exactly one of a literal value, an
 * environment variable name or a file path. `env` and `file` are read on the
 * gateway, not by this process, and a literal is stored encrypted by the
 * server. A secret never shows its value when printed, logged or serialized.
 */
export class Secret {
    readonly #kind: SecretKind;
    readonly #text: string;

    private constructor(kind: SecretKind, text: string) {
        this.#kind = kind;
        this.#text = text;
    }

    /** A literal the server encrypts at rest. */
    static value(value: string): Secret {
        if (!value) throw new Error("a secret value must not be empty");
        return new Secret("value", value);
    }

    /** The value of an environment variable of this process, sent as a literal. */
    static valueFromEnv(name: string, env: Record<string, string | undefined> = defaultEnv()): Secret {
        const found = env[name];
        if (!found) throw new Error(`environment variable ${name} is not set`);
        return new Secret("value", found);
    }

    /** An environment variable the gateway reads. */
    static env(name: string): Secret {
        if (!name) throw new Error("an environment variable name must not be empty");
        return new Secret("env", name);
    }

    /** A file the gateway reads. */
    static file(path: string): Secret {
        if (!path) throw new Error("a file path must not be empty");
        return new Secret("file", path);
    }

    get kind(): SecretKind {
        return this.#kind;
    }

    /** The request shape of the secret. Sent to the API, never printed. */
    toWire(): { value: string } | { env: string } | { file: string } {
        switch (this.#kind) {
            case "value":
                return { value: this.#text };
            case "env":
                return { env: this.#text };
            case "file":
                return { file: this.#text };
        }
    }

    toString(): string {
        return this.#kind === "value" ? "Secret.value(***)" : `Secret.${this.#kind}(${this.#text})`;
    }

    toJSON(): string {
        return this.toString();
    }

    [inspectCustom](): string {
        return this.toString();
    }
}

type Same<A, B> = (<X>() => X extends A ? 1 : 2) extends <X>() => X extends B ? 1 : 2 ? true : false;

type IsOneOf<T, S> = true extends (S extends unknown ? Same<T, S> : never) ? true : false;

/** `T` with each type of `S`, the models of a secret source, replaced by a Secret, which cannot name two sources. */
export type Swap<T, S> = T extends unknown
    ? IsOneOf<T, S> extends true
        ? Secret
        : T extends Date
          ? T
          : T extends readonly (infer U)[]
            ? Swap<U, S>[]
            : T extends object
              ? { [K in keyof T]: Swap<T[K], S> }
              : T
    : never;

/** `value` with each Secret in it as the wire form of its source. */
export function sourcesToWire<T>(value: unknown): T {
    return wire(value) as T;
}

function wire(value: unknown): unknown {
    if (value instanceof Secret) return value.toWire();
    if (Array.isArray(value)) return value.map(wire);
    if (typeof value === "object" && value !== null && Object.getPrototypeOf(value) === Object.prototype) {
        return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, wire(v)]));
    }
    return value;
}
