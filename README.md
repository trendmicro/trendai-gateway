<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/trendai-dark.png">
    <img alt="TrendAI" src=".github/assets/trendai-light.png" width="300">
  </picture>
</p>

<h1 align="center">Trend AI Gateway CLI and SDKs</h1>

<p align="center">
  Control access, security and cost for LLM and MCP traffic, from your terminal and your code.
</p>

<p align="center">
  <a href="https://github.com/trendmicro/trendai-gateway/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/trendmicro/trendai-gateway?label=release&color=d71920"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-blue"></a>
</p>

<p align="center">
  <a href="https://gateway.trendaisecurity.com/docs/"><b>Documentation</b></a> ·
  <a href="#install-the-trendai-cli"><b>Install</b></a> ·
  <a href="#sdks"><b>SDKs</b></a> ·
  <a href="examples"><b>Examples</b></a> ·
  <a href="SECURITY.md"><b>Security</b></a>
</p>

---

Trend AI Gateway sits between your applications and the models and tools they use. It decides who may call what, applies guardrails, routes and meters every request and keeps spend inside budgets. You manage it from the Trend Vision One console, the `trendai` CLI or the API.

| | What it is | Get it |
|---|---|---|
| **trendai CLI** | Administers a gateway, points coding agents at it and runs a coding agent of its own | [Releases](https://github.com/trendmicro/trendai-gateway/releases/latest) or Homebrew |
| **Python SDK** | The management API from Python, sync and async | `pip install trendai-gateway` |
| **TypeScript SDK** | The management API from Node.js 22+, fully typed | `npm install @trendai/gateway` |
| **Examples** | Calling models through the gateway, onboarding an app, managing budgets, spend and events | [`examples/`](examples) |

## Install the trendai CLI

**Homebrew (macOS)**

```bash
brew tap trendmicro/trendai-gateway https://github.com/trendmicro/trendai-gateway
brew install trendmicro/trendai-gateway/trendai
```

**macOS and Linux**

Download the archive for your platform, unpack it and put `trendai` on your `PATH`.

```bash
# macOS, Apple silicon
curl -fsSL https://github.com/trendmicro/trendai-gateway/releases/latest/download/trendai_darwin_arm64.tar.gz | tar -xz
# macOS, Intel
curl -fsSL https://github.com/trendmicro/trendai-gateway/releases/latest/download/trendai_darwin_amd64.tar.gz | tar -xz
# Linux, amd64
curl -fsSL https://github.com/trendmicro/trendai-gateway/releases/latest/download/trendai_linux_amd64.tar.gz | tar -xz
# Linux, arm64
curl -fsSL https://github.com/trendmicro/trendai-gateway/releases/latest/download/trendai_linux_arm64.tar.gz | tar -xz

sudo mv trendai /usr/local/bin/
trendai version
```

**Windows**

In PowerShell, download and unpack the archive. Use `trendai_windows_arm64.zip` on arm64.

```powershell
curl.exe -fsSLO https://github.com/trendmicro/trendai-gateway/releases/latest/download/trendai_windows_amd64.zip
tar -xf trendai_windows_amd64.zip
.\trendai.exe version
```

Move `trendai.exe` to a folder on your `PATH`, or add its folder to `PATH` in the system settings.

A specific version is at `https://github.com/trendmicro/trendai-gateway/releases/download/vX.Y.Z/<archive>`.

<details>
<summary><b>Verify a download</b></summary>

Every release lists the SHA-256 of each archive in `checksums.txt`. Download it next to the archive and check the archive you have.

```bash
curl -fsSLO https://github.com/trendmicro/trendai-gateway/releases/latest/download/checksums.txt
grep ' trendai_linux_amd64.tar.gz$' checksums.txt | sha256sum -c      # Linux
grep ' trendai_darwin_arm64.tar.gz$' checksums.txt | shasum -a 256 -c  # macOS
```

```powershell
(Get-FileHash .\trendai_windows_amd64.zip -Algorithm SHA256).Hash
Select-String trendai_windows_amd64.zip checksums.txt
```

The binaries are signed with TrendAI's code signing certificates. On macOS the binary is also notarized by Apple.

```bash
codesign -dv --verbose=2 trendai
spctl -a -vvv -t install trendai
```

```powershell
Get-AuthenticodeSignature .\trendai.exe
```

</details>

## Quick start

Create a Vision One API key whose role can manage Trend AI Gateway, then sign in and run a command.

```bash
export V1_API_KEY=<your Vision One API key>
trendai login --region us --api-key-from-env V1_API_KEY
trendai config show
trendai gateway model list
```

`trendai --help` lists every command, and `trendai <command> --help` shows the flags and examples of one.

## Call models through the gateway

Applications keep the SDK they already use. Point the OpenAI or Anthropic SDK at the gateway and use a virtual key.

```python
from openai import OpenAI

client = OpenAI(base_url="https://<your-gateway>/v1", api_key="<your virtual key>")
reply = client.chat.completions.create(
    model="chat-default",
    messages=[{"role": "user", "content": "Say hello in five words."}],
)
print(reply.choices[0].message.content)
```

Every call is checked against your policies, metered and shown in the console. The [examples](examples) cover streaming, the Anthropic SDK and the errors the gateway returns.

## SDKs

The SDKs manage the gateway: providers, models, identities, keys, budgets, policies and events.

```bash
pip install trendai-gateway
npm install @trendai/gateway
```

Both read the Vision One API key from `AIGW_API_KEY`. The client takes a region (`au`, `eu`, `in`, `jp`, `mea`, `sg` or `us`), or the base URL of a self-hosted server.

```python
from trendai_gateway import TrendAIGateway

client = TrendAIGateway(region="us")
for organization in client.identity.organizations.list(top=10):
    print(organization.id, organization.name)
```

```ts
import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway({ region: "us" });
const organizations = client.identity.organizations.list({ top: 10 });
for await (const organization of organizations) console.log(organization.id, organization.name);
```

Both SDKs behave the same way:

- **Errors.** A failure is an `ApiError` subclass chosen by status. A failure without a response is an `ApiConnectionError`, or an `ApiTimeoutError` when it timed out.
- **Safe creates.** A create that takes an idempotency key sends a generated one unless you pass `idempotency_key` (`idempotencyKey`), repeats it on every retry, and retries `500`, `502`, `503`, `504`, connection errors and `409` `IdempotencyKeyInFlight`.
- **Typed flags.** `force`, `force_plan` and `dry_run` (`forcePlan`, `dryRun`) replace the raw `TMV1-` headers.
- **Money.** The API counts money as nano-USD strings. `usd_from_nano` and `nano_from_usd` (`usdFromNano`, `nanoFromUsd` and `formatUsd`) convert them.
- **Pagers.** `to_list(limit=None)` and `first()` (`toArray({ limit })` and `first()`) read a list without a loop.
- **Timeouts and retries.** Each attempt times out after 60 seconds and a failed attempt is retried twice. `timeout` and `max_retries` (`maxRetries`) are set on the client or on one request, and a TypeScript request takes an `AbortSignal`.

The TypeScript SDK is ESM only and runs on Node.js 22 or later, where `require()` of an ES module works. The SDKs manage the gateway. Call models with the OpenAI or Anthropic SDK and a virtual key.

The README of each SDK covers filters, paging, updates with ETags, errors and retries: [Python](https://github.com/trendmicro/trendai-gateway/blob/main/sdk/python/README.md) and [TypeScript](https://github.com/trendmicro/trendai-gateway/blob/main/sdk/typescript/README.md).

## Versions and requirements

| | Requires |
|---|---|
| trendai CLI | macOS (arm64, amd64), Linux (amd64, arm64), Windows (amd64, arm64) |
| Python SDK | Python 3.10 or later |
| TypeScript SDK | Node.js 22 or later |

The CLI and SDK versions match the Trend AI Gateway release they ship with. SDK versions can skip numbers when a release changes no SDK code.

## Support and security

Report a vulnerability as [SECURITY.md](SECURITY.md) describes, not in an issue.

This repository is published from TrendAI's release pipeline and does not accept pull requests. Report problems through TrendAI support or open an issue.

## License

[LICENSE](LICENSE) is the Apache License 2.0 and covers the SDK sources in `sdk/`, see also [NOTICE](NOTICE). The `trendai` binaries are distributed under TrendAI's product terms.
