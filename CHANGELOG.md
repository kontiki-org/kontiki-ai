# Changelog

## [0.8.0] - 2026-12-10

When `max_tool_calls` is spent and the model still requests tools, kontiki-ai runs one last completion without tools and completes the run. `usage.forced_finalization` is true on that terminal. `MAX_TOOL_CALLS` is no longer a run failure.

Provider HTTP failures use `LLM_HTTP_ERROR`. An empty HTTP body uses `LLM_EMPTY_RESPONSE`. A non-JSON HTTP body uses `LLM_INVALID_RESPONSE`. With `response_schema`, empty model content and non-JSON content use those same codes; a JSON object that fails the schema still uses `RESPONSE_SCHEMA_INVALID`.

## [0.7.1] - 2026-12-09

An RPC server error or timeout on a tool call is returned to the model as tool output. The run continues. The call still counts toward `max_tool_calls`.

## [0.7.0] - 2026-12-07

`base_url` and `api_key` live on a provider. A profile cites that provider, and `defaults.provider` is inherited. An unknown provider fails startup.

`ai.run.completed` and `ai.run.failed` carry `usage`: the resolved provider and model, the model calls that returned a response, the tool calls the loop handled, the run duration, and the reported tokens. A missing token stays null. A reported zero stays zero. The same block is recorded as registry context. The RPC `consumption` returns the last quotas read for each configured provider and model. Those quotas are the provider's last report. The service does not turn them into a budget and does not block a run.

## [0.6.0] - 2026-12-06

Profiles inherit `model`, `base_url`, `api_key`, `max_tool_calls`, and `max_run_seconds` from `app.ai.defaults`. Tools are a map of service name to RPC names. The text shown to the model is the Registry docstring, or empty when the entrypoint has none.

## [0.5.1] - 2026-12-06

At the start of a run, instructions and input are recorded as registry context. They show on the flow in kontiki_tui.

## [0.5.0] - 2026-12-05

First public release. Requires Kontiki `==2.7.0`.

A client opens a session to `kontiki-ai`, publishes `ai.run.requested`, and receives `ai.run.completed` or `ai.run.failed` on that same session.

The profile in the service config chooses the model and the mesh RPCs the model may call. `ref` is echoed on the terminal event when the request carried one. With `response_schema`, `result` is JSON matching that schema.
