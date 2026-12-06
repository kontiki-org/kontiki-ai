# kontiki-ai

LLM run service for [Kontiki](https://github.com/kontiki-org/kontiki).

It mutualises model calls for mesh clients: admit a run, call a provider (via
LiteLLM), optionally execute allowlisted mesh RPCs as tools, then publish a
terminal event on the same session. No durable jobs, no tools in the client
payload — tool policy is the **profile** in service config.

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
| `ghcr.io/kontiki-org/kontiki-ai:0.6.0` | `==2.7.0` |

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
| `ai.run.completed` | `result`. `ref` when the request had one. |
| `ai.run.failed` | `code`, `message`. `ref` when the request had one. |

`profile` selects `app.ai.profiles`. Omitted, the run uses `default_profile`. `input` is sent to the model as the user message. With `response_schema`, `result` is JSON matching that schema. Without it, `result` is the model text.

### Failure codes

| Code | Meaning |
|------|---------|
| `PROFILE_UNKNOWN` | Unknown profile name. |
| `TOOL_UNRESOLVED` | An allowlisted RPC is missing from the Registry catalogue. |
| `MAX_TOOL_CALLS` | The tool-call budget is spent. |
| `MAX_RUN_SECONDS` | The wall-clock budget is spent. |
| `RESPONSE_SCHEMA_INVALID` | The model output does not match `response_schema`. |
| `RUN_FAILED` | The provider failed, or another unexpected error. |

`TOOL_NOT_ALLOWED` and `INVALID_ARGUMENT` are tool results sent back to the model. The run continues. `TOOL_NOT_ALLOWED` does not count toward `max_tool_calls`.

## `app.ai`

| Key | Default | Description |
|-----|---------|-------------|
| `app.ai.default_profile` | *(required)* | Profile used when the request omits `profile`. |
| `app.ai.defaults` | unset | Values inherited by every profile. |
| `app.ai.profiles` | *(required)* | Map of profile name → profile. |

### `app.ai.defaults`

Same keys as a profile, except `tools`. A key set on a profile replaces the inherited value. `model`, `max_tool_calls`, and `max_run_seconds` are required once inheritance is applied.

| Key | Description |
|-----|-------------|
| `model` | Model id. With `base_url`, the id sent to that endpoint. Without it, a LiteLLM model id (`gpt-4o`, …). |
| `base_url` | OpenAI-compatible API base, such as `http://127.0.0.1:11434/v1`. Unset routes through LiteLLM. |
| `api_key` | Bearer token. With `base_url`, unset sends a placeholder key. Without `base_url`, a set key is passed to LiteLLM; unset leaves LiteLLM on its own credentials. |
| `max_tool_calls` | Counted tool invocations in one run. `0` rejects the first tool call. |
| `max_run_seconds` | Wall-clock budget for the run, in seconds. |

### `app.ai.profiles.<name>`

| Key | Description |
|-----|-------------|
| `model` | See defaults. |
| `base_url` | See defaults. |
| `api_key` | See defaults. |
| `tools` | Allowlist of mesh RPCs offered to the model. A map of service name to RPC names. Empty or omitted means a model call with no tools. |
| `max_tool_calls` | See defaults. |
| `max_run_seconds` | See defaults. |

At the start of a run, kontiki-ai reads the Registry catalogue once and resolves each allowlisted RPC. The tool name is `service.rpc`. The text shown to the model is the Registry docstring, or empty when the entrypoint has none. Only `@rpc` entrypoints are tools. Arguments are checked against the Registry schema before the mesh call. A name outside the allowlist returns `TOOL_NOT_ALLOWED` and does not call the mesh. Invalid arguments return `INVALID_ARGUMENT` and do not call the mesh. An RPC client error is returned to the model and counts. An RPC server error fails the run with `RUN_FAILED`.

```yaml
app:
  ai:
    default_profile: local
    defaults:
      model: qwen2.5
      base_url: http://127.0.0.1:11434/v1
      api_key: null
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
  ghcr.io/kontiki-org/kontiki-ai:0.6.0 \
  --config /config/kontiki-ai.yaml
```

From a checkout:

```bash
poetry run kontiki-ai --config config/kontiki-ai.yaml
```

License: Apache-2.0.
