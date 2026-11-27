# kontiki-service-template

GitHub template for a family of [Kontiki](https://github.com/kontiki-org/kontiki) services. One directory under `services/` is one package and one image. This repository does not deploy a site.

Kontiki baseline: `stack/baseline` (today `2.3.2`).

## Create a family

On the template repository: **Use this template**, then **Create a new repository**. Name that repository after the family.

```bash
git clone <family-repository>
cd <family>
make service NAME=checkout
make up
make run SERVICE=checkout
```

`make service` copies `skeleton/` to `services/<service>` and writes the package name, the Poetry script, `SERVICE_NAME` (`<service>-service`), and `stack/<service>.yaml`. Repeat it for each service. `GET http://127.0.0.1:8080/live/checkout-service` answers 200 once the service is up. The service registers and exposes no RPC.

Several services: one `make run` per terminal. `kontiki-tui` uses `amqp://guest:guest@127.0.0.1:5672` and reads `logs/`.

## Layout

```text
stack/baseline          Kontiki version of the family
stack/common.yaml       AMQP localhost and file logs, for host processes
stack/registry.yaml     AMQP hostname lavinmq, for the registry container
skeleton/               Service stamp. Not started.
services/<service>/     One service, produced by make service
```

`compose.yaml` starts LavinMQ `2.11.1` on `127.0.0.1:5672` and `ghcr.io/kontiki-org/kontiki-registry:2.3.2` on `127.0.0.1:8080`.

## Commands

| Command | Effect |
|---|---|
| `make service NAME=<service>` | Copy `skeleton/` and write the service identifiers. |
| `make up` | LavinMQ and the registry. |
| `make run SERVICE=<service>` | Service in the foreground. |
| `make test` | Behave for every service. No feature file: success. |
| `make test SERVICE=<service>` | Behave for that service. |
| `make image SERVICE=<service>` | Image `<service>:dev`. |
| `make fmt` | isort, then Black. |
| `make lint` | flake8. |
| `make check` | `fmt`, then `lint`. |
| `make down` | Stop the Compose project. |

`make run`, `make test`, and `make image` refuse a `pyproject.toml` whose `kontiki==` pin differs from `stack/baseline`.

The image does not choose the broker URL. Its `CMD` loads the service YAML for a standalone `docker run`. A site Compose replaces that command and mounts mesh YAML (`amqp://guest:guest@lavinmq/`).

## Tests and format

Features live in `services/<service>/tests/integration/`. Steps use `kontiki.testing`. Writing rules: `AGENTS.md`.

Black and isort (line length 88, isort profile `black`) and flake8 (`max-line-length` 88, `E203` ignored) are configured in each service, copied from `skeleton/`.
