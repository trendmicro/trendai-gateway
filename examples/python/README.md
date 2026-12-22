# Python examples

Small scripts for the Trend AI Gateway. The data plane scripts use the stock OpenAI and Anthropic SDKs. The management scripts use the `trendai-gateway` SDK.

```text
pip install trendai-gateway openai anthropic
```

Data plane variables: `AIGW_GATEWAY_URL` is the gateway address, `AIGW_VIRTUAL_KEY` is a virtual key and `AIGW_MODEL` is a model alias, `chat-default` when unset. Management variables: `AIGW_API_KEY`, and `AIGW_REGION` or `AIGW_BASE_URL` for the API address.

| Example | Shows | Environment |
|---|---|---|
| `chat.py` | A chat completion through the OpenAI SDK, with token usage | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` |
| `stream.py` | A streamed chat completion | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` |
| `anthropic_messages.py` | A Messages request through the Anthropic SDK | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` |
| `handle_errors.py` | Telling apart 401, 403 `insufficient_permissions` and `model_disabled`, 429 `budget_exceeded` and 400 `policy_violation` | `AIGW_GATEWAY_URL`, `AIGW_VIRTUAL_KEY` |
| `onboard_app.py` | Creating a project, a service account and a virtual key, then calling a model with that key | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL`, `AIGW_ORGANIZATION_ID`, `AIGW_GATEWAY_URL` |
| `list_catalog.py` | Listing providers, model aliases and models | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` |
| `budgets.py` | Creating a monthly budget rule for a project and reading budget balances | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL`, `AIGW_PROJECT_ID` |
| `spend_report.py` | Spend and requests by provider over 30 days | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` |
| `search_events.py` | Searching refused requests and reading their content | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` |
| `audit.py` | Listing role bindings and searching the audit log | `AIGW_API_KEY`, `AIGW_REGION` or `AIGW_BASE_URL` |
