# trendai-gateway

Python SDK for the Trend AI Gateway API, version 0.2.68. It needs Python 3.10 or newer and has a synchronous client (`TrendAIGateway`) and an asynchronous one (`AsyncTrendAIGateway`) with the same methods.

It manages the gateway: providers, models, identities, keys, budgets, policies and events. Applications call models through the gateway with the OpenAI or Anthropic SDK and a virtual key. [examples/python](https://github.com/trendmicro/trendai-gateway/tree/main/examples/python) has scripts for both.

## Install

```text
pip install trendai-gateway
```

## Connect

Connect to a region, or to a self-hosted server by its API base URL. The API key comes from the `AIGW_API_KEY` variable, or from the `api_key` argument.

```python notest
from trendai_gateway import TrendAIGateway

client = TrendAIGateway(region="us")
self_hosted = TrendAIGateway(base_url="https://gateway.example.com/internal/gw/v1")
```

The regions are `au`, `eu`, `in`, `jp`, `mea`, `sg`, `us`. `AIGW_REGION` and `AIGW_BASE_URL` set them from the environment.

The examples below read the key and base URL from the environment.

## List

A list returns a pager. Iterating it follows every page, and `total` is the number of matching items the server counted for the first page. `to_list(limit=None)` collects the items and `first()` returns the first one or `None`, and both stop fetching once they have what they need. Each list takes a typed `filter`, whose fields and operators are the ones the list declares, and an `order_by` from the fields it sorts by. A type checker rejects a field or operator the list does not declare. `filter_raw` takes a raw `TMV1-Filter` expression instead. Write either one plainly, in any script: the SDK percent-encodes the header.

<!-- example: list -->
```python
from trendai_gateway import TrendAIGateway, desc
from trendai_gateway.filters import ListOrganizationsOrderBy

client = TrendAIGateway()
organizations = client.identity.organizations.list(
    top=50,
    filter={"name": {"contains": "plat"}},
    order_by=desc(ListOrganizationsOrderBy.NAME),
)
print(organizations.total)
for organization in organizations:
    print(organization.id, organization.name)
```

<!-- example: pager_helpers -->
```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway()
newest = client.identity.organizations.list(top=50).first()
some = client.identity.organizations.list(top=50).to_list(limit=10)
print(newest and newest.name, len(some))
```

## Update with an ETag

A model returned by `get` carries its `etag`. A write takes `if_match` as that model, as an ETag string, or as `"auto"`, which reads the current ETag first. A field set to `None` is cleared and an omitted field is left alone.

<!-- example: update -->
```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway()
organization = client.identity.organizations.get("o1")
client.identity.organizations.update("o1", if_match=organization, name="Platform", description=None)
client.identity.organizations.update("o1", if_match="auto", name="Platform team")
```

## Read a transcript

`fetch_event_content` reads the content of any number of events, such as the LLM calls of one session. It asks in batches of one search page, asks again for the ids the server's byte budget left out, and merges the answers: each body appears once however many turns repeat it. An id the caller cannot see is in `missing`. A caller without the content permission gets the references and no bodies. `fetch_event_content_async` does the same for `AsyncTrendAIGateway`.

<!-- example: event_content -->
```python
from trendai_gateway import TrendAIGateway, fetch_event_content

client = TrendAIGateway()
content = fetch_event_content(client, ["e1", "e2"])
for event in content.events:
    for ref in event.refs:
        body = content.bodies.get(ref.hash)
        if body is not None and body.state == "raw":
            print(event.id, ref.role, body.body)
print(content.missing)
```

## Errors

Every failure is an `ApiError`. One that the server answered has `status`, `code`, `message`, `request_id` and `retry_after`, and a subclass exists for each status, so a stale ETag is a `PreconditionFailedError`. A failure without a response, such as a refused connection, is an `ApiConnectionError` with `status` 0, and a request that timed out is an `ApiTimeoutError`, a subclass of it. `except ApiError` catches all of them.

<!-- example: errors -->
```python
from trendai_gateway import TrendAIGateway
from trendai_gateway.errors import PreconditionFailedError

client = TrendAIGateway()
try:
    client.identity.organizations.update("o1", if_match='"stale"', name="Platform")
except PreconditionFailedError as error:
    print(error.status, error.code, error.request_id)
```

```python notest
from trendai_gateway.errors import ApiConnectionError, ApiError, ApiTimeoutError

try:
    client.identity.organizations.get("o1")
except ApiTimeoutError:
    print("timed out")
except ApiConnectionError:
    print("no response")
except ApiError as error:
    print(error.status)
```

## Idempotent creates

A create that takes an idempotency key sends one on every call: the `idempotency_key` you pass, or a generated UUID. Every retry of the call sends the same key, so a retry that follows a lost response cannot create the resource twice. These calls are retried on `500`, `502`, `503`, `504`, a connection error and `409` `IdempotencyKeyInFlight`. Pass your own key to repeat a call from another process.

<!-- example: idempotent_create -->
```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway()
organization = client.identity.organizations.create(name="Platform", idempotency_key="platform-2026-12")
print(organization.id)
```

## Delete what has dependents

A delete that would affect other resources is refused with a `ConflictError`. Its `details` list everything the delete would do, each resource with its `kind`, `id`, `name` and `action` (`deleted` or `unlinked`), and the error's `plan_token` identifies that plan. Repeat the delete with `force=True` and the error's `plan_token` as `force_plan` to carry out exactly what was shown: if the plan changed in between, the server refuses again with the new plan and token.

<!-- example: refused_delete -->
```python
from trendai_gateway import TrendAIGateway
from trendai_gateway.errors import ConflictError

client = TrendAIGateway()
try:
    client.resources.providers.delete("p1")
except ConflictError as error:
    for item in error.details:
        print(item.kind, item.name, item.action)
    client.resources.providers.delete("p1", force=True, force_plan=error.plan_token)
```

The token is optional. Use it when a person reviewed the plan, so the delete goes ahead only if the plan is still the one shown. In a script that accepts any cascade, force alone deletes whatever the plan is at that moment.

<!-- example: force_delete -->
```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway()
client.resources.providers.delete("p1", force=True)
```

A dry run asks what a delete would do and deletes nothing. It returns the plan with its `plan_token`. `details` is empty when nothing else is affected, and the token is still set.

<!-- example: dry_run_delete -->
```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway()
plan = client.resources.providers.delete("p1", dry_run=True)
if plan:
    for item in plan.details:
        print(item.kind, item.name, item.action)
    client.resources.providers.delete("p1", force=True, force_plan=plan.plan_token)
```

A create or an update can be previewed the same way. `preview_create` and `preview_update` check the request like the real write and return the model as it would read after it, without writing anything. The model has no etag, and a previewed create has no id yet. A form reads the profile a model inherits by previewing an update with `override=None`.

<!-- example: preview_update -->
```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway()
model = client.resources.models.preview_update("m1", override=None)
print(model.profile.context_window, model.profile_sources["contextWindow"])
```

## Money

The API counts money as nano-USD strings, so no amount loses precision. `usd_from_nano` turns one into a `Decimal`, and `nano_from_usd` takes a `Decimal`, an `int` or a `str` and rounds half up to a whole nano. A `float` is refused.

<!-- example: money -->
```python
from decimal import Decimal

from trendai_gateway import nano_from_usd, usd_from_nano

assert nano_from_usd("12.5") == "12500000000"
assert usd_from_nano("12500000000") == Decimal("12.5")
```

## Async

The async client has the same methods. Its pager iterates with `async for`, and `to_list` and `first` are awaited.

<!-- example: async -->
```python
import asyncio

from trendai_gateway import AsyncTrendAIGateway


async def main() -> None:
    async with AsyncTrendAIGateway() as client:
        organizations = await client.identity.organizations.list(top=50)
        async for organization in organizations:
            print(organization.id, organization.name)


asyncio.run(main())
```

## Secrets

A secret in a request is exactly one of a literal value, an environment variable or a file. The environment variable and file are read by the gateway, not by the SDK. A `Secret` never shows its value when printed or logged.

```python notest
from trendai_gateway import Secret

Secret.value("sk-...")
Secret.value_from_env("OPENAI_API_KEY")
Secret.env("OPENAI_API_KEY")
Secret.file("/run/secrets/openai")
```

## Retries and timeouts

A request is retried twice by default and each attempt times out after 60 seconds. Set `timeout` (seconds, or an `httpx.Timeout`) and `max_retries` on the client, or for one call in `request_options`, which takes `timeout`, `max_retries` and `additional_headers`.

```python notest
client = TrendAIGateway(timeout=30, max_retries=4)
client.identity.organizations.get("o1", request_options={"timeout": 5, "max_retries": 0})
```

Transport errors and the statuses 408, 429, 502, 503 and 504 are retried, and `Retry-After` is honoured up to 60 seconds. A `POST` or `PATCH` is retried only on 429 or when the connection failed before the request was sent, except an idempotent create, which is retried as [described above](#idempotent-creates). A `DELETE` answered 404 after a retry counts as deleted. An `httpx_client` you pass in is used as given, so it bypasses this retry policy. Give it a retrying transport if you need one.
