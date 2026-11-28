# Agent notes

Read these for the Kontiki version pinned in `pyproject.toml`:

- `docs/features.md` — service structure, delegates, RPC, events, tasks
- `docs/advanced-features.md` — integration testing helpers (`kontiki.testing`)

This repository is one Kontiki service: one package and one image.
It does not deploy a site: no Ansible, no subscription rules, no site secrets.

## Identity

Keep the package name, the console script, and the service `name` unless asked to change them.

## Code

The service class carries `name`, its delegates, and `Messenger` when it publishes or calls.
Methods are `@rpc`, `@on_event`, `@http`, or `@task`, and forward to the delegate.
Business logic lives in the delegate.

An expected RPC failure uses `rpc_error`. Any other exception propagates.
Format with `make fmt`. Check with `make lint`. `make check` runs both.
Do not add an environment variable, an RPC, or a branch whose only purpose is the test suite.
The image does not choose the broker URL. Configuration is the `--config` files.

## Features

A scenario is readable without the step definitions.
It shows the configuration, the trigger, and the observable effects, in that order.

The service loads the Given YAML as written.
The step text carries the method, the event type, the HTTP method, and the URL.
The DocString carries the payload.
Do not name mocks, Behave, or the harness.
The same outcome expects the same full payload.

## Steps

Use `kontiki.testing` (`MockService`, `MockServiceManager`, `MockServiceRunner`).
Write the Given YAML to a temp file unchanged and start the service with it.
`Service setup completed` is logged before consumers are bound: after that line, the process must still be alive.
Integration tests need a broker (`make run-amqp` / `make test`); do not start a real ServiceRegistry.
