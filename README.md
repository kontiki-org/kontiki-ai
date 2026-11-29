# kontiki-ai

LLM run service for [Kontiki](https://github.com/kontiki-org/kontiki).

It mutualises model calls for mesh clients: admit a run, call a provider (via
LiteLLM), optionally execute allowlisted mesh RPCs as tools, then publish a
terminal event. No durable jobs, no sticky session, no tools in the client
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

Kontiki: `==2.5.0` in `pyproject.toml`. One package, one image. This repository
does not deploy a site. Architecture notes:
[`docs/exploration.md`](docs/exploration.md).

## Surface

Service bus name: **`kontiki-ai`**.

| Event | Payload |
|-------|---------|
| `ai.run.requested` | `ref?`, `profile?`, `instructions?`, `input`, `response_schema?` |
| `ai.run.completed` | `ref?`, `result` |
| `ai.run.failed` | `ref?`, `code`, `message` |

- `ref` is echoed on terminals when present.
- `profile` selects an entry under `app.ai.profiles`; omitted → `default_profile`.
- `input` is JSON-serialised as the user message.
- `response_schema` (optional): when set, `result` is validated JSON matching that
  schema; otherwise `result` is free-form model text.

### Failure codes

| Code | Meaning |
|------|---------|
| `PROFILE_UNKNOWN` | Unknown profile name |
| `TOOL_UNRESOLVED` | Allowlisted `(service, rpc)` missing from the Registry catalogue |
| `TOOL_NOT_ALLOWED` | Tool outside the profile allowlist (tool error; run may continue) |
| `MAX_TOOL_CALLS` | Tool invocation budget exceeded |
| `MAX_RUN_SECONDS` | Wall-clock budget exceeded |
| `RESPONSE_SCHEMA_INVALID` | Final model output does not match `response_schema` |
| `RUN_FAILED` | Provider or other unexpected failure |

## Configuration

```yaml
kontiki:
  amqp:
    url: amqp://guest:guest@localhost/
  http:
    disable: true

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
|-------|------|
| `model` | LiteLLM model id (with `base_url`: OpenAI-compatible endpoint) |
| `base_url` | Optional OpenAI-compatible API base |
| `api_key` | Optional; with `base_url` alone a placeholder key is used |
| `tools` | Profile allowlist of mesh RPCs exposed as tools (`[]` = no tools) |
| `max_tool_calls` | Max counted tool invocations in the run (`TOOL_NOT_ALLOWED` is not counted) |
| `max_run_seconds` | Wall-clock budget for the handler |

Invalid or incomplete config fails at startup (`config_model`).

## Tools

1. For each allowlist entry, resolve the RPC entrypoint via Registry `get_services`.
2. Build an OpenAI-compatible tool: name `service.rpc`, description from Registry
   docstring (config `description` overrides), parameters from the exported schema.
3. On each `tool_call`, gate on the profile allowlist; refused calls return
   `TOOL_NOT_ALLOWED` with no mesh call.
4. For allowlisted tools, validate arguments against the Registry schema before
   `Messenger.call`; invalid args return `INVALID_ARGUMENT`, are logged, and no
   mesh call is emitted.

Only `@rpc` surfaces are tools.

## Layout

```text
kontiki_ai/             Service package
tests/integration/      Behave features and steps
docs/exploration.md     Architecture exploration
compose.yaml            LavinMQ for integration tests
Dockerfile              Image for this service
```

## Commands

| Command | Effect |
|---|---|
| `make run-amqp` | LavinMQ on `127.0.0.1:5672`. |
| `make down-amqp` | Stop the Compose project. |
| `make test` | Behave (starts LavinMQ if there are features). |
| `make publish` | Tags and pushes the version from `pyproject.toml`; Actions publishes `ghcr.io/<owner>/kontiki-ai:<version>`. Bump first with `poetry version x.y.z`. |
| `make fmt` / `make lint` / `make check` | Format and lint. |

The image does not choose the broker URL. A site Compose passes `--config` and
mounts mesh YAML.

## Tests

Features live in `tests/integration/`. Steps use `kontiki.testing`. Writing
rules: `AGENTS.md`. Do not start a real ServiceRegistry for Behave.
