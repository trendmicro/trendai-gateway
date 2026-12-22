# TypeScript examples

Runnable scripts for Trend AI Gateway. The data plane scripts use the stock OpenAI and Anthropic SDKs pointed at the gateway. The management scripts use `@trendai/gateway`. They need Node 22 or newer.

```bash
npm install
npx tsx chat.ts
```

The data plane scripts read `AIGW_GATEWAY_URL` (the gateway address, for example `https://gateway.example.com`) and `AIGW_VIRTUAL_KEY`. `AIGW_MODEL` is the alias to call and defaults to `chat-default`. The management scripts read `AIGW_API_KEY` and either `AIGW_REGION` (`au`, `eu`, `in`, `jp`, `mea`, `sg`, `us`) or `AIGW_BASE_URL` for a self-hosted server.

| Script | Shows | Environment | Run |
|---|---|---|---|
| `chat.ts` | A chat completion with the OpenAI SDK | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` | `npx tsx chat.ts` |
| `stream.ts` | A streamed chat completion | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` | `npx tsx stream.ts` |
| `anthropic.ts` | A Messages call with the Anthropic SDK | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` | `npx tsx anthropic.ts` |
| `errors.ts` | Telling apart `401`, `403`, `429` `budget_exceeded` and `400` `policy_violation` | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` | `npx tsx errors.ts` |
| `onboard-app.ts` | Creating a project, a service account and a virtual key, then calling a model with that key | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL`, `AIGW_GATEWAY_URL`, `AIGW_ORGANIZATION_ID` | `npx tsx onboard-app.ts` |
| `models.ts` | Listing model aliases, enabled models and providers | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` | `npx tsx models.ts` |
| `budgets.ts` | Creating a budget rule for a project and reading the project's budget | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL`, `AIGW_PROJECT_ID` | `npx tsx budgets.ts` |
| `spend.ts` | Reading 30 days of spend by provider and by day | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` | `npx tsx spend.ts` |
| `events.ts` | Searching denied calls and reading their content | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` | `npx tsx events.ts` |
| `access.ts` | Listing role bindings with their role names | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` | `npx tsx access.ts` |
