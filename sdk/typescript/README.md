# @trendai/gateway

TypeScript SDK for the Trend AI Gateway API, version 0.2.68. It runs on Node 22 or newer and ships its own types. The package is ESM only: use `import`, or `require()` it on Node 22.12 or newer, which loads ES modules.

It manages the gateway: providers, models, identities, keys, budgets, policies and events. Applications call models through the gateway with the OpenAI or Anthropic SDK and a virtual key. [examples/typescript](https://github.com/trendmicro/trendai-gateway/tree/main/examples/typescript) has scripts for both.

## Install

```text
npm install @trendai/gateway
```

## Connect

Connect to a region, or to a self-hosted server by its API base URL. The API key comes from `apiKey` or the `AIGW_API_KEY` variable.

```ts notest
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway({ region: "us", apiKey: "..." });
const selfHosted = new TrendAIGateway({ baseUrl: "https://gateway.example.com/internal/gw/v1", apiKey: "..." });
```

The regions are `au`, `eu`, `in`, `jp`, `mea`, `sg`, `us`. `AIGW_REGION` and `AIGW_BASE_URL` set them from the environment.

The examples below read the key and base URL from the environment.

## List

A list returns a pager at once and fetches the first page when you first use it. Iterating it follows every page, and `await pager.total()` is the number of matching items the server counted for the first page. `toArray({ limit })` collects the items and `first()` returns the first one or `undefined`, and both stop fetching once they have what they need. Each list takes a typed `filter`, whose fields and operators are the ones the list declares, and an `orderBy` from the fields it sorts by. The compiler rejects a field or operator the list does not declare. `filterRaw` takes a raw `TMV1-Filter` expression instead. Write either one plainly, in any script: the SDK percent-encodes the header.

<!-- example: list -->
```ts
import { ListOrganizationsOrderBy, TrendAIGateway, desc } from "@trendai/gateway";

const client = new TrendAIGateway();
const organizations = client.identity.organizations.list({
    top: 50,
    filter: { name: { contains: "plat" } },
    orderBy: desc(ListOrganizationsOrderBy.name),
});
console.log(await organizations.total());
for await (const organization of organizations) {
    console.log(organization.id, organization.name);
}
```

<!-- example: pager_helpers -->
```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
const newest = await client.identity.organizations.list({ top: 50 }).first();
const some = await client.identity.organizations.list({ top: 50 }).toArray({ limit: 10 });
console.log(newest?.name, some.length);
```

## Update with an ETag

A model returned by `get` carries its `etag`. A write takes `ifMatch` as that model, as an ETag string, or as `"auto"`, which reads the current ETag first. A field set to `null` is cleared and an omitted field is left alone.

<!-- example: update -->
```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
const organization = await client.identity.organizations.get("o1");
await client.identity.organizations.update("o1", { ifMatch: organization, name: "Platform", description: null });
await client.identity.organizations.update("o1", { ifMatch: "auto", name: "Platform team" });
```

## Errors

Every failure is an `ApiError`. One that the server answered has `status`, `code`, `message`, `requestId` and `retryAfter`, and a subclass exists for each status, so a stale ETag is a `PreconditionFailedError`. A failure without a response, such as a refused connection, is an `ApiConnectionError` with `status` 0, and a request that timed out is an `ApiTimeoutError`, a subclass of it. `instanceof ApiError` matches all of them. An abort you trigger with your own `AbortSignal` stays an `AbortError`.

<!-- example: errors -->
```ts
import { PreconditionFailedError, TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
try {
    await client.identity.organizations.update("o1", { ifMatch: '"stale"', name: "Platform" });
} catch (error) {
    if (error instanceof PreconditionFailedError) {
        console.log(error.status, error.code, error.requestId);
    }
}
```

```ts notest
import { ApiConnectionError, ApiError, ApiTimeoutError } from "@trendai/gateway";

try {
    await client.identity.organizations.get("o1");
} catch (error) {
    if (error instanceof ApiTimeoutError) console.log("timed out");
    else if (error instanceof ApiConnectionError) console.log("no response");
    else if (error instanceof ApiError) console.log(error.status);
    else throw error;
}
```

## Idempotent creates

A create that takes an idempotency key sends one on every call: the `idempotencyKey` you pass, or a generated UUID. Every retry of the call sends the same key, so a retry that follows a lost response cannot create the resource twice. These calls are retried on `500`, `502`, `503`, `504`, a connection error and `409` `IdempotencyKeyInFlight`. Pass your own key to repeat a call from another process.

<!-- example: idempotent_create -->
```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
const organization = await client.identity.organizations.create({ name: "Platform", idempotencyKey: "platform-2026-12" });
console.log(organization.id);
```

## Delete what has dependents

A delete that would affect other resources is refused with a `ConflictError`. Its `details` list everything the delete would do, each resource with its `kind`, `id`, `name` and `action` (`deleted` or `unlinked`), and `planToken` identifies that plan. Repeat the delete with `force: true` and the error's `planToken` as `forcePlan` to carry out exactly what was shown: if the plan changed in between, the server refuses again with the new plan and token.

<!-- example: refused_delete -->
```ts
import { ConflictError, TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
try {
    await client.resources.providers.delete("p1");
} catch (error) {
    if (error instanceof ConflictError) {
        for (const item of error.details) {
            console.log(item.kind, item.name, item.action);
        }
        await client.resources.providers.delete("p1", { force: true, forcePlan: error.planToken });
    }
}
```

The token is optional. Use it when a person reviewed the plan, so the delete goes ahead only if the plan is still the one shown. In a script that accepts any cascade, force alone deletes whatever the plan is at that moment.

<!-- example: force_delete -->
```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
await client.resources.providers.delete("p1", { force: true });
```

A dry run asks what a delete would do and deletes nothing. It returns the plan with its `planToken`. `details` is empty when nothing else is affected, and the token is still set.

<!-- example: dry_run_delete -->
```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
const plan = await client.resources.providers.delete("p1", { dryRun: true });
if (plan) {
    for (const item of plan.details) {
        console.log(item.kind, item.name, item.action);
    }
    await client.resources.providers.delete("p1", { force: true, forcePlan: plan.planToken });
}
```

A create or an update can be previewed the same way. `previewCreate` and `previewUpdate` check the request like the real write and return the model as it would read after it, without writing anything. The model has no etag, and a previewed create has no id yet. A form reads the profile a model inherits by previewing an update with `override: null`.

<!-- example: preview_update -->
```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();
const model = await client.resources.models.previewUpdate("m1", { override: null });
console.log(model.profile?.contextWindow, model.profileSources?.["contextWindow"]);
```

## Read a transcript

`fetchEventContent` reads the content of any number of events, such as the LLM calls of one session. It asks in batches of one search page, asks again for the ids the server's byte budget left out, and merges the answers: each body appears once however many turns repeat it. An id the caller cannot see is in `missing`. A caller without the content permission gets the references and no bodies.

<!-- example: event_content -->
```ts
import { TrendAIGateway, fetchEventContent } from "@trendai/gateway";

const client = new TrendAIGateway();
const content = await fetchEventContent(client, ["e1", "e2"]);
for (const event of content.events) {
    for (const ref of event.refs) {
        const body = content.bodies[ref.hash];
        if (body?.state === "raw") console.log(event.id, ref.role, body.body);
    }
}
console.log(content.missing);
```

## Money

The API counts money as nano-USD strings, so no amount loses precision. `usdFromNano` turns one into a number, `nanoFromUsd` takes a number or a decimal string and rounds half up to a whole nano, and `formatUsd` formats one as currency. Pass amounts you must keep exact as strings.

<!-- example: money -->
```ts
import assert from "node:assert/strict";
import { formatUsd, nanoFromUsd, usdFromNano } from "@trendai/gateway";

assert.equal(nanoFromUsd("12.5"), "12500000000");
assert.equal(usdFromNano("12500000000"), 12.5);
assert.equal(formatUsd("12500000000", { locale: "en-US" }), "$12.50");
```

## Secrets

A secret in a request is exactly one of a literal value, an environment variable or a file. The environment variable and file are read by the gateway, not by the SDK. A `Secret` never shows its value when printed or logged.

```ts notest
import { Secret } from "@trendai/gateway";

Secret.value("sk-...");
Secret.valueFromEnv("OPENAI_API_KEY");
Secret.env("OPENAI_API_KEY");
Secret.file("/run/secrets/openai");
```

## Retries and timeouts

A request is retried twice by default and each attempt times out after 60 seconds. Set `timeout` (seconds) and `maxRetries` on the client, or for one call in its options, together with an `abortSignal` that cancels the call, including the wait between retries.

```ts notest
const client = new TrendAIGateway({ timeout: 30, maxRetries: 4 });
const controller = new AbortController();
await client.identity.organizations.get("o1", { timeout: 5, maxRetries: 0, abortSignal: controller.signal });
```

Transport errors and the statuses 408, 429, 502, 503 and 504 are retried, and `Retry-After` is honoured up to 60 seconds. A `POST` or `PATCH` is retried only on 429 or when the connection failed before the request was sent, except an idempotent create, which is retried as [described above](#idempotent-creates). A `DELETE` answered 404 after a retry counts as deleted.
