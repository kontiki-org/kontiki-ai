# Changelog

## [0.5.0] - 2026-12-05

First public release. Requires Kontiki `==2.7.0`.

A client opens a session to `kontiki-ai`, publishes `ai.run.requested`, and receives `ai.run.completed` or `ai.run.failed` on that same session.

The profile in the service config chooses the model and the mesh RPCs the model may call. `ref` is echoed on the terminal event when the request carried one. With `response_schema`, `result` is JSON matching that schema.
