# kontiki-ai

LLM run service for [Kontiki](https://github.com/kontiki-org/kontiki).

It mutualises model calls for mesh clients: admit a run, call the provider
named by the profile, optionally execute allowlisted mesh RPCs as tools, then
publish a terminal event on the same session. No durable jobs, no tools in the
client payload — tool policy is the **profile** in service config.

```text
┌─────────────┐  publish ai.run.requested                  ┌────────────┐
│  mesh       │ ─────────────────────────────────────────► │ kontiki-ai │──► LLM
│  clients    │ ◄── ai.run.completed | ai.run.failed       │            │◄── tools
└─────────────┘                                            └────────────┘
                                                              │
                                                              ▼
                                                         Messenger.call
                                                         (allowlisted RPC)
```

Service name: `kontiki-ai`. Framework options (`kontiki.*`) are documented with Kontiki. Restart the service after a YAML change. An invalid config fails at startup.

| Image | Kontiki |
|--------|---------|
| `ghcr.io/kontiki-org/kontiki-ai:0.7.0` | `==2.7.0` |

## Call

Open a session, publish on it, and handle both terminal events with `in_session=True`. `ref` comes back on the terminal when the request carried one. Several runs can share one session; `ref` tells them apart. If either process stops, that session is gone: open another.

```python
session = await self.messenger.open_session("kontiki-ai")
await session.publish(
    "ai.run.requested",
    {
        "ref": "stock-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {"sku": "SKU-9"},
    },
)
```

```python
@on_event("ai.run.completed", in_session=True)
async def on_completed(self, payload):
    ...

@on_event("ai.run.failed", in_session=True)
async def on_failed(self, payload):
    ...
```

| Event | Fields |
|-------|--------|
| `ai.run.requested` | `input` (required). `ref`, `profile`, `instructions`, `response_schema` optional. |
| `ai.run.completed` | `result`, `usage`. `ref` when the request had one. |
| `ai.run.failed` | `code`, `message`, `usage`. `ref` when the request had one. |

`profile` selects `app.ai.profiles`. Omitted, the run uses `default_profile`. `input` is sent to the model as the user message. With `response_schema`, `result` is JSON matching that schema. Without it, `result` is the model text.

At the start of a run, instructions and input are recorded as registry context. At the end, `usage` is recorded the same way.

### `usage`

Present on both terminal events, including a run that fails after some responses. `duration_ms` is the wall-clock time from the start of the run to the terminal event.

| Field | Meaning |
|-------|---------|
| `provider`, `model` | The values resolved for this run. Both are null when the run fails before a profile is resolved. |
| `model_calls` | Model calls that returned a response. A call that times out or fails before a response counts as zero and adds no tokens. |
| `tool_calls` | Tool calls the loop handled. The call that hits `MAX_TOOL_CALLS` is not included. |
| `tokens.input`, `tokens.output`, `tokens.total`, `tokens.cached` | Sum of the figures the model reported. A missing figure stays null for the whole run. A reported zero stays zero. |

```json
"usage": {
  "provider": "local",
  "model": "qwen2.5",
  "model_calls": 1,
  "tool_calls": 0,
  "duration_ms": 840,
  "tokens": {
    "input": 11,
    "output": 2,
    "total": 13,
    "cached": 4
  }
}
```

### Failure codes

| Code | Meaning |
|------|---------|
| `PROFILE_UNKNOWN` | Unknown profile name. |
| `TOOL_UNRESOLVED` | An allowlisted RPC is missing from the Registry catalogue. |
| `MAX_RUN_SECONDS` | The wall-clock budget is spent. |
| `LLM_HTTP_ERROR` | The provider returned an HTTP error status. |
| `LLM_EMPTY_RESPONSE` | The provider returned an empty body, or the model returned empty content under `response_schema`. |
| `LLM_INVALID_RESPONSE` | The provider returned a non-JSON body, or the model content is not JSON under `response_schema`. |
| `RESPONSE_SCHEMA_INVALID` | The model JSON does not match `response_schema`. |
| `RUN_FAILED` | Another unexpected error. |

`TOOL_NOT_ALLOWED`, `INVALID_ARGUMENT`, and mesh RPC failures (`RpcClientError`, `RpcServerError`, `RpcTimeoutError`) are tool results sent back to the model. The run continues. `TOOL_NOT_ALLOWED` does not count toward `max_tool_calls`.

## `app.ai`

| Key | Default | Description |
|-----|---------|-------------|
| `app.ai.default_profile` | *(required)* | Profile used when the request omits `profile`. |
| `app.ai.providers` | *(required)* | Map of provider name → connection. |
| `app.ai.defaults` | unset | Values inherited by every profile. |
| `app.ai.profiles` | *(required)* | Map of profile name → profile. |

### `app.ai.providers.<name>`

| Key | Description |
|-----|-------------|
| `base_url` | OpenAI-compatible API base, such as `http://127.0.0.1:11434/v1`. Unset routes through LiteLLM. |
| `api_key` | Bearer token. With `base_url`, unset sends a placeholder key. Without `base_url`, a set key is passed to LiteLLM; unset leaves LiteLLM on its own credentials. |

### `app.ai.defaults`

Same keys as a profile, except `tools`. A key set on a profile replaces the inherited value. `provider`, `model`, `max_tool_calls`, and `max_run_seconds` are required once inheritance is applied. A missing or unknown provider fails startup.

| Key | Description |
|-----|-------------|
| `provider` | Name of an entry in `app.ai.providers`. |
| `model` | Model id sent to that provider. |
| `max_tool_calls` | Counted tool invocations in one run. When the budget is spent, one last completion runs without tools and the run completes with `usage.forced_finalization`. |
| `max_run_seconds` | Wall-clock budget for the run, in seconds. |

### `app.ai.profiles.<name>`

| Key | Description |
|-----|-------------|
| `provider` | See defaults. |
| `model` | See defaults. One provider can serve several models. |
| `tools` | Allowlist of mesh RPCs offered to the model. A map of service name to RPC names. Empty or omitted means a model call with no tools. |
| `max_tool_calls` | See defaults. |
| `max_run_seconds` | See defaults. |

At the start of a run, kontiki-ai reads the Registry catalogue once and resolves each allowlisted RPC. The tool name is `service.rpc`. The text shown to the model is the Registry docstring, or empty when the entrypoint has none. Only `@rpc` entrypoints are tools. Arguments are checked against the Registry schema before the mesh call. A name outside the allowlist returns `TOOL_NOT_ALLOWED` and does not call the mesh. Invalid arguments return `INVALID_ARGUMENT` and do not call the mesh. An RPC client error, server error, or timeout is returned to the model and counts; the run continues.

```yaml
app:
  ai:
    default_profile: local
    providers:
      local:
        base_url: http://127.0.0.1:11434/v1
        api_key: null
    defaults:
      provider: local
      model: qwen2.5
      max_tool_calls: 8
      max_run_seconds: 120
    profiles:
      local:
        max_tool_calls: 0
        max_run_seconds: 60
      ops_agent:
        tools:
          inventory: [get_stock]
          orders: [get_order]
```

## `consumption`

RPC with no arguments. It returns every configured `(provider, model)` pair, the profiles that cite it, and the last quotas read on a response for that pair. `quotas` is null until a response carries a recognized rate-limit header. A later response with no recognized quota leaves the previous list in place. The figures are that process's last reading. They are lost on restart. kontiki-ai does not allocate the quota and does not refuse a run because of it.

```json
{
  "local": {
    "qwen2.5": {
      "quotas": [
        {
          "metric": "tokens",
          "window": "minute",
          "limit": 5000000,
          "remaining": 4980000,
          "reset_at": null,
          "observed_at": "2026-12-07T09:15:02+00:00"
        }
      ],
      "profiles": ["local", "ops_agent"]
    }
  }
}
```

`metric` is `tokens`, `requests`, `input_tokens`, or `output_tokens`. `window` is the name carried by the header, or null. `reset_at` is an absolute timestamp when the header is one, and null otherwise. A duration such as `6m0s` stays null.

## Install

```bash
pip install kontiki-ai
```

The package version is the image tag. After install the command is `kontiki-ai`.

## Run

The image does not choose the broker URL. Pass it with `--config`.

```bash
docker run --rm \
  -v "$PWD/config:/config:ro" \
  ghcr.io/kontiki-org/kontiki-ai:0.7.0 \
  --config /config/kontiki-ai.yaml
```

From a checkout:

```bash
poetry run kontiki-ai --config config/kontiki-ai.yaml
```

License: Apache-2.0.
