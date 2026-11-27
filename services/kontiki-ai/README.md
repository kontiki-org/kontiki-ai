# kontiki-ai

Kontiki service `kontiki-ai-service`. It mutualises LLM calls for mesh clients: admit a run, call a provider (via LiteLLM), optionally execute allowlisted mesh RPCs as tools, then publish a terminal event.

No durable jobs, no sticky session to the caller, no tools supplied in the client payload. Tool policy is the **profile** in service config.

## Flow

```text
Client       →  publish ai.run.requested
kontiki-ai   →  resolve profile → load tools from Registry (allowlist)
             →  LLM loop (bounded) ↔ Messenger.call for allowed tools
Client       ←  ai.run.completed | ai.run.failed
```

The run is the `@on_event` handler. Competing consumers; the client filters terminals on `ref`.

## Events

| Event | Payload |
|---|---|
| `ai.run.requested` | `ref?`, `profile?`, `instructions?`, `input`, `response_schema?` |
| `ai.run.completed` | `ref?`, `result` |
| `ai.run.failed` | `ref?`, `code`, `message` |

- `ref` is echoed on terminals when present.
- `profile` selects an entry under `app.ai.profiles`; omitted → `default_profile`.
- `input` is JSON-serialised as the user message.
- `response_schema` (optional): when set, `result` is validated JSON matching that schema; otherwise `result` is free-form model text (or structured object after validation).

### Failure codes

| Code | Meaning |
|---|---|
| `PROFILE_UNKNOWN` | Unknown profile name |
| `TOOL_UNRESOLVED` | Allowlisted `(service, rpc)` missing from the Registry catalogue |
| `TOOL_NOT_ALLOWED` | Model proposed a tool outside the profile allowlist (returned as a tool error; run may continue) |
| `MAX_TOOL_CALLS` | Tool invocation budget exceeded |
| `MAX_RUN_SECONDS` | Wall-clock budget exceeded |
| `RESPONSE_SCHEMA_INVALID` | Final model output does not match `response_schema` |
| `RUN_FAILED` | Provider or other unexpected failure |

## Configuration

Under `app.ai`:

```yaml
app:
  ai:
    default_profile: local
    profiles:
      local:
        base_url: http://127.0.0.1:11434/v1
        model: qwen2.5
        tools: []
        max_tool_calls: 0
        max_run_seconds: 60
      ops_agent:
        base_url: http://127.0.0.1:11434/v1
        model: qwen2.5
        max_tool_calls: 8
        max_run_seconds: 120
        tools:
          - service: inventory
            rpc: get_stock
            # description: optional override of the Registry docstring
          - service: orders
            rpc: get_order
```

| Field | Role |
|---|---|
| `model` | LiteLLM model id (with `base_url`: OpenAI-compatible endpoint) |
| `base_url` | Optional OpenAI-compatible API base |
| `api_key` | Optional; with `base_url` alone a placeholder key is used |
| `tools` | Profile allowlist of mesh RPCs exposed as tools (`[]` = no tools) |
| `max_tool_calls` | Max successful tool invocations in the run |
| `max_run_seconds` | Wall-clock budget for the handler |

Stack defaults for local host runs: `stack/kontiki-ai.yaml`.

## Tools

1. For each allowlist entry, resolve the RPC entrypoint via Registry `get_services`.
2. Build an OpenAI-compatible tool: name `service.rpc`, description from Registry docstring (config `description` overrides), parameters from the exported schema.
3. On each `tool_call`, gate on the profile allowlist; allowed → `Messenger.call`; refused → tool error payload, no mesh call.

Only `@rpc` surfaces are tools. Descriptions default to Registry docstrings so authors do not duplicate prose in AI config.

## Run and test

From the repository root (with `make up` already started):

```bash
make run SERVICE=kontiki-ai
make test SERVICE=kontiki-ai
```

Integration features: `tests/integration/features/`. Steps use `kontiki.testing` and mock the LLM HTTP API plus mesh peers.
