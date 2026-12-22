type Same<A, B> = (<X>() => X extends A ? 1 : 2) extends <X>() => X extends B ? 1 : 2 ? true : false;

type Lift<V, R> = V extends unknown
    ? Same<V, R> extends true
        ? string
        : V extends readonly (infer U)[]
          ? Same<U, R> extends true
              ? string[]
              : V
          : V
    : never;

type Arity<V, R> =
    Same<NonNullable<V>, R> extends true
        ? "one"
        : NonNullable<V> extends readonly (infer U)[]
          ? Same<U, R> extends true
              ? "many"
              : "none"
          : "none";

type IdKey<K, V, R> = K extends string
    ? Arity<V, R> extends "one"
        ? `${K}Id`
        : Arity<V, R> extends "many"
          ? `${K extends `${infer S}s` ? S : K}Ids`
          : K
    : K;

/** `T` with each top-level property that is a `R`, or a list of them, taking the plain id instead under an `Id` or `Ids` name. */
export type RefIds<T, R> = { [K in keyof T as IdKey<K, T[K], R>]: Lift<T[K], R> };

const ID = (value: unknown): unknown => (typeof value === "string" ? { id: value } : value);

function wireName(field: string, names: readonly string[]): string | undefined {
    if (field.endsWith("Ids")) {
        const stem = field.slice(0, -3);
        return names.find((n) => n === stem + "s" || n === stem);
    }
    if (field.endsWith("Id")) {
        const stem = field.slice(0, -2);
        return names.includes(stem) ? stem : undefined;
    }
    return undefined;
}

/** `value` with the plain ids under the `Id` and `Ids` forms of `names` as the references they name. */
export function refIds<T>(value: unknown, names: readonly string[]): T {
    if (typeof value !== "object" || value === null) return value as T;
    const out: Record<string, unknown> = {};
    for (const [field, v] of Object.entries(value)) {
        const wire = field === "body" ? undefined : wireName(field, names);
        if (field === "body") out[field] = refIds(v, names);
        else if (wire !== undefined) out[wire] = Array.isArray(v) ? v.map(ID) : ID(v);
        else out[field] = v;
    }
    return out as T;
}
