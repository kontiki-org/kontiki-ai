# kontiki-ai

Family repository for the [Kontiki](https://github.com/kontiki-org/kontiki) service that runs LLM jobs for the mesh: admit a request, call a provider, optionally invoke allowlisted mesh RPCs as tools, publish a terminal event.

Kontiki baseline: `stack/baseline` (today `2.4.0`).

This repository does not deploy a site: no Ansible, no subscription rules, no site secrets. One directory under `services/` is one package and one image.

## Quick start

```bash
make up
make run SERVICE=kontiki-ai
```

`GET http://127.0.0.1:8080/live/kontiki-ai-service` answers 200 once the service is up. Publish `ai.run.requested`; consume `ai.run.completed` or `ai.run.failed` and filter on `ref`.

Behaviour, contracts, and config: [`services/kontiki-ai/README.md`](services/kontiki-ai/README.md).

## Layout

```text
stack/baseline          Kontiki version of the family
stack/common.yaml       AMQP localhost and file logs, for host processes
stack/registry.yaml     AMQP hostname lavinmq, for the registry container
skeleton/               Service stamp. Not started.
services/kontiki-ai/    The AI run service
```

`compose.yaml` starts LavinMQ `2.11.1` on `127.0.0.1:5672` and the Kontiki registry on `127.0.0.1:8080`.

## Commands

| Command | Effect |
|---|---|
| `make service NAME=<service>` | Copy `skeleton/` and write the service identifiers. |
| `make up` | LavinMQ and the registry. |
| `make run SERVICE=kontiki-ai` | Service in the foreground. |
| `make test` | Behave for every service. |
| `make test SERVICE=kontiki-ai` | Behave for kontiki-ai. |
| `make image SERVICE=kontiki-ai` | Image `kontiki-ai:dev`. |
| `make fmt` | isort, then Black. |
| `make lint` | flake8. |
| `make check` | `fmt`, then `lint`. |
| `make down` | Stop the Compose project. |

`make run`, `make test`, and `make image` refuse a `pyproject.toml` whose `kontiki==` pin differs from `stack/baseline`.

The image does not choose the broker URL. Its `CMD` loads the service YAML for a standalone `docker run`. A site Compose replaces that command and mounts mesh YAML (`amqp://guest:guest@lavinmq/`).

## Tests and format

Features live in `services/kontiki-ai/tests/integration/`. Steps use `kontiki.testing`. Writing rules: `AGENTS.md`.

Black and isort (line length 88, isort profile `black`) and flake8 (`max-line-length` 88, `E203` ignored) are configured in each service.
